from django.core.management.base import BaseCommand
from academics.services import run_scheduled_marks_generation


class Command(BaseCommand):
    help = "Generate missing marks according to the student's current semester and scheduled dates."

    def handle(self, *args, **options):
        try:
            result = run_scheduled_marks_generation()
            self.stdout.write(self.style.SUCCESS(str(result)))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Marks generation failed: {e}"))