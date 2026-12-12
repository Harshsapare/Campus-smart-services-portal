
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import StudentProfile
from academics.models import StudentAcademicRecord
from academics.services import (
    run_scheduled_marks_generation,
    run_semester_promotion,
)


class RollbackTest(Exception):
    pass


class Command(BaseCommand):
    help = "Safely test daily automation for one student and roll back changes."

    def add_arguments(self, parser):
        parser.add_argument(
            "--student-id",
            required=True,
            help="Student ID to use for the test.",
        )

    def handle(self, *args, **options):
        student_id = options["student_id"]

        profile = StudentProfile.objects.filter(
            student_id=student_id,
            graduated=False,
        ).first()

        if not profile:
            raise CommandError(
                f"Active student {student_id} was not found."
            )

        record = StudentAcademicRecord.objects.filter(
            student=profile
        ).first()

        if not record:
            raise CommandError(
                f"Academic record for {student_id} was not found."
            )

        self.stdout.write(
            self.style.WARNING(
                f"Starting rollback test for {student_id}"
            )
        )

        try:
            with transaction.atomic():
                # 1. December 15: Generate odd-semester marks.
                self.stdout.write("\n--- DECEMBER 15: MARKS ---")
                result = run_scheduled_marks_generation(
                    today=date(2026, 12, 15),
                    test_student_id=student_id,
                )
                self.stdout.write(str(result))

                # 2. December 16: Promote odd semester students.
                self.stdout.write("\n--- DECEMBER 16: PROMOTION ---")
                result = run_semester_promotion(
                    today=date(2026, 12, 16),
                    test_student_id=student_id,
                )
                self.stdout.write(str(result))

                # 3. June 30: Generate even-semester marks.
                self.stdout.write("\n--- JUNE 30: MARKS ---")
                result = run_scheduled_marks_generation(
                    today=date(2027, 6, 30),
                    test_student_id=student_id,
                )
                self.stdout.write(str(result))

                # 4. July 1: Promote even-semester students.
                self.stdout.write("\n--- JULY 1: PROMOTION ---")
                result = run_semester_promotion(
                    today=date(2027, 7, 1),
                    test_student_id=student_id,
                )
                self.stdout.write(str(result))

                # 5. Test graduation separately.
                self.stdout.write("\n--- GRADUATION TEST ---")

                record.refresh_from_db()
                record.current_semester = 8
                record.save(update_fields=["current_semester"])

                result = run_semester_promotion(
                    today=date(2027, 6, 30),
                    test_student_id=student_id,
                )
                self.stdout.write(str(result))

                # Force rollback of every change above.
                raise RollbackTest()

        except RollbackTest:
            self.stdout.write(
                self.style.SUCCESS(
                    "\nROLLBACK COMPLETE: All test database changes "
                    "were rolled back."
                )
            )

        profile.refresh_from_db()
        record.refresh_from_db()

        self.stdout.write(
            f"\nOriginal student state restored:\n"
            f"Student: {profile.student_id}\n"
            f"Year: {profile.year}\n"
            f"Semester: {record.current_semester}\n"
            f"Graduated: {profile.graduated}"
        )
