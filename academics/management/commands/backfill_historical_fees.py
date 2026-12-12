
from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import StudentProfile, FeePayment
from accounts.views import create_student_fee_records


class Command(BaseCommand):
    help = "Backfill historical academic fee payments for existing students."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview changes without saving them.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]

        students = StudentProfile.objects.filter(
            graduated=False
        ).order_by("student_id")

        self.stdout.write(
            f"Students to process: {students.count()}"
        )

        try:
            with transaction.atomic():

                for student in students:
                    self.stdout.write(
                        f"\nStudent: {student.student_id} "
                        f"| Admission: {student.admission_year} "
                        f"| Current year: {student.year}"
                    )

                    # Create missing previous-year historical payments.
                    create_student_fee_records(student)

                    # Explicitly correct the payment date authorized
                    # by the user for this existing payment.
                    if student.student_id == "2025CSE002":
                        payment = FeePayment.objects.filter(
                            fee_record__student=student,
                            fee_record__academic_year=1,
                            status="CONFIRMED",
                            amount=200000,
                            payment_date=date(2026, 12, 11),
                        ).first()

                        if payment:
                            payment.payment_date = date(2026, 6, 30)
                            payment.save(update_fields=["payment_date"])

                            self.stdout.write(
                                self.style.SUCCESS(
                                    "Corrected 2025CSE002 Year 1 "
                                    "payment date to June 30, 2026."
                                )
                            )

                if dry_run:
                    transaction.set_rollback(True)
                    self.stdout.write(
                        self.style.WARNING(
                            "\nDRY RUN: All changes were rolled back."
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.SUCCESS(
                            "\nHistorical fee backfill completed."
                        )
                    )

        except Exception as error:
            raise RuntimeError(
                f"Historical fee backfill failed: {error}"
            ) from error
