
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import StudentProfile
from academics.models import StudentAcademicRecord


class Command(BaseCommand):
    help = "Initialize semester records for existing students."

    @transaction.atomic
    def handle(self, *args, **options):
        semester_mapping = {
            1: 1,
            2: 3,
            3: 5,
            4: 7,
        }

        created_count = 0
        existing_count = 0

        students = StudentProfile.objects.all()

        for student in students:
            if student.graduated:
                semester = 8
            else:
                semester = semester_mapping.get(student.year, 1)

            record, created = StudentAcademicRecord.objects.get_or_create(
                student=student,
                defaults={"current_semester": semester},
            )

            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Initialization completed. "
                f"Created: {created_count}, "
                f"Already existing: {existing_count}"
            )
        )
