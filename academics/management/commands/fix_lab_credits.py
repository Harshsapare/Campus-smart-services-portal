
from decimal import Decimal
from django.core.management.base import BaseCommand
from academics.models import Subject


class Command(BaseCommand):
    help = "Correct all laboratory subjects to 1.5 credits."

    def handle(self, *args, **options):
        labs = Subject.objects.filter(subject_type="LAB")
        updated = 0

        for subject in labs:
            if subject.credits != Decimal("1.5"):
                subject.credits = Decimal("1.5")
                subject.save(update_fields=["credits"])
                updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Completed. Corrected {updated} laboratory subjects. "
                f"Total laboratory subjects: {labs.count()}."
            )
        )
