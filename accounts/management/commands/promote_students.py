
from django.core.management.base import BaseCommand
from accounts.academic import promote_students


class Command(BaseCommand):
    help = "Promote eligible students for the current academic session."

    def handle(self, *args, **options):
        count = promote_students()

        self.stdout.write(
            self.style.SUCCESS(
                f"Academic promotion completed. {count} students promoted."
            )
        )
