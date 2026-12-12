from django.core.management.base import BaseCommand

from academics.services import generate_missing_marks_for_all_students


class Command(BaseCommand):
    help = "Generate missing demo marks up to each student's current semester."

    def handle(self, *args, **options):
        result = generate_missing_marks_for_all_students()
        self.stdout.write(self.style.SUCCESS(result))