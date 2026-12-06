
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import StudentProfile


def student_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        user = request.user

        # Admins must use the Campus Admin Dashboard.
        if user.is_staff or user.is_superuser:
            return redirect("admin_dashboard")

        # Hotel managers must use their own portal.
        if hasattr(user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        # Only registered student accounts can access student pages.
        if not StudentProfile.objects.filter(user=user).exists():
            return redirect("login")

        return view_func(request, *args, **kwargs)

    return wrapper
