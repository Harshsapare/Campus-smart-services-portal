
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from academics.services import run_semester_promotion


class DryRunRollback(Exception):
    """Force the dry-run database transaction to roll back."""


class Command(BaseCommand):
    help = "Run automatic semester promotion safely."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Test promotion without saving database changes.",
        )

        parser.add_argument(
            "--date",
            type=str,
            help="Simulate a date in YYYY-MM-DD format (dry-run only).",
        )

    def handle(self, *args, **options):
        simulated_date = None

        if options["date"]:
            if not options["dry_run"]:
                raise CommandError(
                    "--date can only be used together with --dry-run."
                )

            try:
                simulated_date = date.fromisoformat(options["date"])
            except ValueError:
                raise CommandError(
                    "Invalid date. Use YYYY-MM-DD format."
                )

        if options["dry_run"]:
            result = None

            try:
                with transaction.atomic():
                    result = run_semester_promotion(
                        today=simulated_date,
                        dry_run=True,
                    )
                    raise DryRunRollback()

            except DryRunRollback:
                self.stdout.write(
                    self.style.WARNING(
                        f"DRY RUN: {result}\n"
                        "All database changes were rolled back. "
                        "No students were actually promoted."
                    )
                )

            return

        result = str(run_semester_promotion())

        if result.startswith(
                ("Promotion completed.", "Graduation completed.")
        ):
            self.stdout.write(self.style.SUCCESS(result))
        else:
            self.stdout.write(self.style.WARNING(result))
