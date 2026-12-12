
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from academics.services import (
    run_scheduled_marks_generation,
    run_semester_promotion,
)


class Command(BaseCommand):
    help = "Run production marks generation, fee clearance and semester promotion."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Test automation without saving database changes.",
        )
        parser.add_argument(
            "--date",
            type=str,
            help="Simulate a date in YYYY-MM-DD format (dry-run only).",
        )

    def handle(self, *args, **options):
        if options["date"] and not options["dry_run"]:
            raise CommandError("--date can only be used together with --dry-run.")

        today = timezone.localdate()

        if options["date"]:
            try:
                today = date.fromisoformat(options["date"])
            except ValueError:
                raise CommandError("Invalid date. Use YYYY-MM-DD format.")

        dry_run = options["dry_run"]

        if dry_run:
            self.stdout.write(
                self.style.WARNING(f"DRY RUN — no changes should be saved. Date: {today}")
            )
        else:
            self.stdout.write(
                self.style.WARNING(f"LIVE AUTOMATION — Date: {today}")
            )

        if (today.month, today.day) == (12, 15):
            result = run_scheduled_marks_generation(
                today=today,
                dry_run=dry_run,
            )
            self.stdout.write(str(result))

        elif (today.month, today.day) == (6, 30):
            marks_result = run_scheduled_marks_generation(
                today=today,
                dry_run=dry_run,
            )
            self.stdout.write(f"Semester marks: {marks_result}")

            promotion_result = run_semester_promotion(
                today=today,
                dry_run=dry_run,
            )
            self.stdout.write(f"Fee clearance and graduation: {promotion_result}")

        elif (today.month, today.day) in [(12, 16), (7, 1)]:
            result = run_semester_promotion(
                today=today,
                dry_run=dry_run,
            )
            self.stdout.write(str(result))

        else:
            self.stdout.write(
                self.style.WARNING(
                    f"No scheduled automation is required on {today}."
                )
            )

        if dry_run:
            self.stdout.write(
                self.style.WARNING("Dry-run completed. Check the results above.")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Production automation completed.")
            )
