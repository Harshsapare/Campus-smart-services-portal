
from datetime import date

from django.core.management.base import BaseCommand
from django.utils import timezone

from attendance.services import (
    generate_historical_attendance_for_all_students,
)


class Command(BaseCommand):
    help = "Generate missing historical and current semester attendance."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            type=date.fromisoformat,
            help="Generate attendance for one specific date (YYYY-MM-DD).",
        )

    def handle(self, *args, **options):

        today = timezone.localdate()
        attendance_date = options.get("date")

        if attendance_date and attendance_date > today:
            self.stdout.write(
                self.style.ERROR(
                    "Future attendance dates cannot be generated."
                )
            )
            return

        if attendance_date:
            self.stdout.write(
                self.style.NOTICE(
                    f"Generating attendance only for {attendance_date}..."
                )
            )
        else:
            self.stdout.write(
                self.style.NOTICE(
                    f"Generating attendance through {today}..."
                )
            )

        result = generate_historical_attendance_for_all_students(
            today=today,
            attendance_date=attendance_date,
        )

        self.stdout.write("")

        self.stdout.write(
            self.style.SUCCESS(
                "Attendance generation completed successfully."
            )
        )

        self.stdout.write(
            f"Students processed: {result['students_processed']}"
        )

        self.stdout.write(
            f"New sessions created: {result['sessions_created']}"
        )

        self.stdout.write(
            f"New attendance records created: {result['records_created']}"
        )

        self.stdout.write(
            f"Existing PENDING records updated: {result['records_updated']}"
        )

        self.stdout.write(
            f"Sessions skipped: {result['sessions_skipped']}"
        )

        if attendance_date:
            self.stdout.write(
                "Existing PRESENT and ABSENT records were preserved."
            )
            self.stdout.write(
                "Existing PENDING records were updated to PRESENT or ABSENT."
            )
        else:
            self.stdout.write(
                "Existing attendance records were not overwritten."
            )
