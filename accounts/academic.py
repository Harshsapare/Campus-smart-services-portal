
from django.db import transaction
from django.utils import timezone

from .models import StudentProfile


def get_academic_session_year(date=None):
    date = date or timezone.localdate()

    if date.month >= 7:
        return date.year

    return date.year - 1


@transaction.atomic
def promote_students(date=None):
    """
    Promote students according to their admission year.

    Promotion happens from July 1 each year.
    Students on promotion hold are not promoted.
    Student IDs and admission years remain unchanged.
    """
    date = date or timezone.localdate()

    # Do not promote students before July.
    if date.month < 7:
        return 0

    session_year = get_academic_session_year(date)

    profiles = (
        StudentProfile.objects
        .select_for_update()
        .filter(
            graduated=False,
            discontinued=False,
            promotion_hold=False,
        )
    )

    promoted = 0

    for profile in profiles:
        expected_year = session_year - profile.admission_year + 1

        if expected_year < 1:
            continue

        if expected_year > 4:
            profile.graduated = True
            profile.save(update_fields=["graduated"])
            continue

        if profile.year < expected_year:
            profile.year = expected_year
            profile.save(update_fields=["year"])
            promoted += 1

    return promoted
