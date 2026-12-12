
from django.core.management.base import BaseCommand
from academics.services import run_semester_promotion


class Command(BaseCommand):
    help = "Run the current semester promotion system."

    def handle(self, *args, **options):
        result = run_semester_promotion()
        self.stdout.write(self.style.SUCCESS(str(result)))
