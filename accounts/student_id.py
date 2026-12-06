
from django.db import transaction, IntegrityError

from .models import StudentProfile


@transaction.atomic
def generate_student_id(admission_year, department):
    prefix = f"{admission_year}{department}"

    existing_ids = (
        StudentProfile.objects
        .filter(student_id__startswith=prefix)
        .values_list("student_id", flat=True)
    )

    highest_number = 0

    for student_id in existing_ids:
        suffix = student_id[len(prefix):]

        if suffix.isdigit():
            highest_number = max(highest_number, int(suffix))

    next_number = highest_number + 1

    return f"{prefix}{next_number:03d}"
