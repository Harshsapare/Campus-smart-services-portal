from django.contrib.auth import get_user_model
from django.db.models import Count

from .models import StudentProfile

User = get_user_model()


def account_counts(request):
    department_counts = (
        StudentProfile.objects
        .values("department")
        .annotate(total=Count("id"))
        .order_by("department")
    )

    year_counts = (
        StudentProfile.objects
        .values("year")
        .annotate(total=Count("id"))
        .order_by("year")
    )

    return {
        "total_admin_accounts": User.objects.filter(
            is_superuser=True
        ).count(),

        "total_student_accounts": StudentProfile.objects.filter(
            graduated=False,
            discontinued=False
        ).count(),

        "department_counts": department_counts,
        "year_counts": year_counts,
    }