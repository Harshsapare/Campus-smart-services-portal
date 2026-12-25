
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Notification


# --------------------------------------------------
# NOTIFICATION HISTORY
# --------------------------------------------------

@login_required
def notification_history(request):
    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by("-created_at")

    return render(
        request,
        "notifications/history.html",
        {
            "notifications": notifications,
        },
    )


# --------------------------------------------------
# ACKNOWLEDGE GENERAL NOTIFICATIONS
# Timetable notifications are excluded.
# --------------------------------------------------

@login_required
@require_POST
def acknowledge_all(request):
    Notification.objects.filter(
        recipient=request.user,
        acknowledged_at__isnull=True,
    ).exclude(
        category="TIMETABLE"
    ).update(
        acknowledged_at=timezone.now()
    )

    return redirect("dashboard")


# --------------------------------------------------
# ACKNOWLEDGE TIMETABLE NOTIFICATIONS
# Independent from general notifications.
# --------------------------------------------------

@login_required
@require_POST
def acknowledge_timetable(request):
    Notification.objects.filter(
        recipient=request.user,
        category="TIMETABLE",
        acknowledged_at__isnull=True,
    ).update(
        acknowledged_at=timezone.now()
    )

    return redirect("dashboard")
