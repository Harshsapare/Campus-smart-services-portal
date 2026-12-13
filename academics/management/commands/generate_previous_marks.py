
from django.core.management.base import BaseCommand
from academics.services import generate_missing_marks_for_all_students


class Command(BaseCommand):
    help = "Generate missing demo marks for all students' previous semesters."

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.WARNING(
                "Starting previous-semester marks generation..."
            )
        )

        result = generate_missing_marks_for_all_students()

        self.stdout.write(
            self.style.SUCCESS(result)
        )
