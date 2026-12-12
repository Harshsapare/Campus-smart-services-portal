
from django.core.management.base import BaseCommand
from django.utils import timezone

from academics.services import (
    run_scheduled_marks_generation,
    run_semester_promotion,
)


class Command(BaseCommand):
    help = "Run scheduled marks generation, fee clearance and semester promotion."

    def handle(self, *args, **options):
        today = timezone.localdate()

        self.stdout.write(f"Daily automation started: {today}")

        # Marks generation: December 15 and June 30
        self.stdout.write("\n--- MARKS GENERATION ---")
        marks_result = run_scheduled_marks_generation(
            today=today,
            dry_run=True,
        )
        self.stdout.write(str(marks_result))

        # Fee clearance and promotion/graduation:
        # June 30, July 1 and December 16
        self.stdout.write("\n--- SEMESTER PROMOTION / FEE CLEARANCE ---")
        promotion_result = run_semester_promotion(
            today=today,
            dry_run=True,
        )
        self.stdout.write(str(promotion_result))

        self.stdout.write(
            self.style.SUCCESS("\nDaily automation check completed.")
        )
