
from django.contrib.auth import get_user_model
from django.db.models import Count
from .models import StudentProfile


def account_counts(request):
    User = get_user_model()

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
        "total_admin_accounts": User.objects.filter(is_staff=True).count(),
        "total_student_accounts": StudentProfile.objects.count(),
        "department_counts": department_counts,
        "year_counts": year_counts,
    }
