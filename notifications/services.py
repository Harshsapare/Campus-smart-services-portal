
from accounts.models import StudentProfile
from .models import Notification


def create_notification(
    student,
    category,
    title,
    message,
    target_url="",
):
    """Create a notification for one student's account."""

    if not student or not student.user_id:
        return None

    return Notification.objects.create(
        recipient=student.user,
        category=category,
        title=title,
        message=message,
        target_url=target_url,
    )


def notify_all_students(
    category,
    title,
    message,
    target_url="",
):
    """Create the same announcement notification for every student."""

    notifications = [
        Notification(
            recipient_id=user_id,
            category=category,
            title=title,
            message=message,
            target_url=target_url,
        )
        for user_id in StudentProfile.objects.values_list(
            "user_id",
            flat=True,
        )
    ]

    return Notification.objects.bulk_create(notifications)
