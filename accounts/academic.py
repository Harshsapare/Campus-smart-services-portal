
from datetime import date
from decimal import Decimal

from django.utils import timezone

from .models import StudentProfile, FeeRecord


ANNUAL_FEE = Decimal("200000.00")


def get_academic_session_year(date=None):
    date = date or timezone.localdate()

    if date.month >= 7:
        return date.year

    return date.year - 1


def promote_students(date=None):
    """
    Semester promotion is handled by academics.services.

    Retained for compatibility with existing imports.
    Does not independently promote students.
    """
    return 0
