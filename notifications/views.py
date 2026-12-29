from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Notification


# --------------------------------------------------
# NOTIFICATION HISTORY
# --------------------------------------------------

@login_required
def notification_history(request):
    all_notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by("-created_at")

    total_notifications = all_notifications.count()

    # AJAX request: fetch only the next 20 notifications
    if request.GET.get("ajax") == "1":
        try:
            offset = max(0, int(request.GET.get("offset", 0)))
        except (TypeError, ValueError):
            offset = 0

        next_notifications = all_notifications[offset:offset + 20]

        data = []

        for notification in next_notifications:
            data.append({
                "category": notification.get_category_display(),
                "is_acknowledged": notification.is_acknowledged,
                "title": notification.title,
                "message": notification.message,
                "created_at": timezone.localtime(
                    notification.created_at
                ).strftime("%d %b %Y, %I:%M %p"),
                "target_url": notification.target_url or "",
            })

        return JsonResponse({
            "notifications": data,
            "next_offset": offset + len(data),
            "has_more": total_notifications > offset + len(data),
        })

    # Normal page load: show the first 10
    notifications = all_notifications[:10]

    return render(
        request,
        "notifications/history.html",
        {
            "notifications": notifications,
            "has_more": total_notifications > 10,
            "next_offset": len(notifications),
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