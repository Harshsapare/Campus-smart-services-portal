
from django.db import transaction
from django.db.models.signals import pre_save, post_save, pre_delete
from django.dispatch import receiver
from django.urls import reverse

from accounts.models import StudentProfile, FeePayment
from academics.models import StudentMark, SemesterPromotionHistory
from complaints.models import Complaint
from hostel.models import HostelRequest
from notices.models import Notice
from events.models import Event
from food.models import FoodOrder

from .models import Notification


# --------------------------------------------------
# COMMON NOTIFICATION FUNCTIONS
# --------------------------------------------------

def create_notification(
    recipient_id,
    category,
    title,
    message,
    target_url="",
):
    if not recipient_id:
        return

    Notification.objects.create(
        recipient_id=recipient_id,
        category=category,
        title=title,
        message=message,
        target_url=target_url,
    )


def notify_all_students(category, title, message, target_url=""):
    student_ids = StudentProfile.objects.filter(
        user__is_active=True,
        graduated=False,
    ).values_list("user_id", flat=True)

    notifications = [
        Notification(
            recipient_id=user_id,
            category=category,
            title=title,
            message=message,
            target_url=target_url,
        )
        for user_id in student_ids
    ]

    if notifications:
        Notification.objects.bulk_create(notifications)


# --------------------------------------------------
# MARKS
# Notify when marks are added, edited, deleted,
# or automatically generated.
# --------------------------------------------------

MARK_SCORE_FIELDS = [
    "internal_test_1",
    "internal_test_2",
    "assignments",
    "semester_exam_marks",
]

MARK_FIELDS = MARK_SCORE_FIELDS + ["mark_source"]


def has_actual_marks(mark):
    return any(
        getattr(mark, field, None) is not None
        for field in MARK_SCORE_FIELDS
    )


@receiver(pre_save, sender=StudentMark)
def marks_pre_save(sender, instance, **kwargs):
    instance._send_marks_notification = False
    instance._marks_notification_title = ""

    if not instance.pk:
        if has_actual_marks(instance):
            instance._send_marks_notification = True

            if instance.mark_source == "AUTO":
                instance._marks_notification_title = (
                    "Automatic Marks Generated"
                )
            else:
                instance._marks_notification_title = "Marks Added"

        return

    old = sender.objects.filter(pk=instance.pk).first()

    if not old:
        return

    changed = any(
        getattr(old, field, None) != getattr(instance, field, None)
        for field in MARK_FIELDS
    )

    if not changed:
        return

    old_has_marks = has_actual_marks(old)
    new_has_marks = has_actual_marks(instance)

    if instance.mark_source == "AUTO":
        if not old_has_marks and new_has_marks:
            title = "Automatic Marks Generated"
        else:
            title = "Automatic Marks Updated"
    else:
        if not old_has_marks and new_has_marks:
            title = "Marks Added"
        else:
            title = "Marks Updated"

    instance._send_marks_notification = True
    instance._marks_notification_title = title



@receiver(post_save, sender=StudentMark)
def marks_post_save(sender, instance, created, **kwargs):
    if not getattr(instance, "_send_marks_notification", False):
        return

    # Automatic marks notifications are handled once per semester
    # by generate_demo_marks_for_student().
    if instance.mark_source == "AUTO":
        return

    title = (
        instance._marks_notification_title
        or "Marks Updated"
    )

    subject_name = instance.subject.subject_name

    message = (
        f"{subject_name} marks for Semester {instance.semester} "
        f"have been updated."
    )

    student_user_id = instance.student.user_id
    target_url = reverse("academics:student_marks")

    transaction.on_commit(
        lambda: create_notification(
            recipient_id=student_user_id,
            category="MARKS",
            title=title,
            message=message,
            target_url=target_url,
        )
    )



@receiver(pre_delete, sender=StudentMark)
def marks_pre_delete(sender, instance, **kwargs):
    student_user_id = instance.student.user_id
    subject_name = instance.subject.subject_name
    semester = instance.semester

    transaction.on_commit(
        lambda: create_notification(
            recipient_id=student_user_id,
            category="MARKS",
            title="Marks Deleted",
            message=(
                f"{subject_name} marks for Semester {semester} "
                "have been deleted."
            ),
            target_url=reverse("academics:student_marks"),
        )
    )


# --------------------------------------------------
# COMPLAINTS
# Notify when staff changes complaint status.
# --------------------------------------------------

@receiver(pre_save, sender=Complaint)
def complaint_pre_save(sender, instance, **kwargs):
    instance._complaint_status_changed = False

    if not instance.pk:
        return

    old = sender.objects.filter(pk=instance.pk).first()

    if old and old.status != instance.status:
        instance._complaint_status_changed = True
        instance._old_complaint_status = old.status


@receiver(post_save, sender=Complaint)
def complaint_post_save(sender, instance, created, **kwargs):
    if created or not getattr(
        instance, "_complaint_status_changed", False
    ):
        return

    old_status = instance._old_complaint_status
    new_status = instance.status

    transaction.on_commit(
        lambda: create_notification(
            recipient_id=instance.student_id,
            category="COMPLAINT",
            title="Complaint Status Updated",
            message=(
                f"Your complaint '{instance.title}' status changed "
                f"from {old_status} to {new_status}."
            ),
            target_url=reverse(
                "complaint_detail",
                args=[instance.pk],
            ),
        )
    )


# --------------------------------------------------
# HOSTEL REQUESTS
# Notify when staff changes hostel request status.
# --------------------------------------------------

@receiver(pre_save, sender=HostelRequest)
def hostel_pre_save(sender, instance, **kwargs):
    instance._hostel_status_changed = False

    if not instance.pk:
        return

    old = sender.objects.filter(pk=instance.pk).first()

    if old and old.status != instance.status:
        instance._hostel_status_changed = True
        instance._old_hostel_status = old.status


@receiver(post_save, sender=HostelRequest)
def hostel_post_save(sender, instance, created, **kwargs):
    if created or not getattr(
        instance, "_hostel_status_changed", False
    ):
        return

    old_status = instance._old_hostel_status
    new_status = instance.status

    transaction.on_commit(
        lambda: create_notification(
            recipient_id=instance.student_id,
            category="HOSTEL",
            title="Hostel Request Updated",
            message=(
                f"Your {instance.request_type} request status changed "
                f"from {old_status} to {new_status}."
            ),
            target_url=reverse(
                "hostel_request_detail",
                args=[instance.pk],
            ),
        )
    )



# FEE PAYMENTS
@receiver(post_save, sender=FeePayment)
def fee_payment_post_save(sender, instance, created, **kwargs):
    if not created or instance.status != "CONFIRMED":
        return

    reference = instance.reference or ""

    is_annual_clearance = reference.startswith(
        "AUTO_FEE_CLEARANCE_"
    )

    is_previous_year_clearance = reference.startswith(
        "SYSTEM_PREVIOUS_YEAR_CREDIT_"
    )

    is_cash_payment = (
        instance.payment_method == "CASH"
        and not is_annual_clearance
    )

    # Ignore ordinary demo payments and unrelated payment types.
    if not (
        is_cash_payment
        or is_annual_clearance
        or is_previous_year_clearance
    ):
        return

    student_user_id = instance.fee_record.student.user_id
    academic_year = instance.fee_record.academic_year_name

    if is_annual_clearance or is_previous_year_clearance:
        title = "Previous Fees Automatically Cleared"
        message = (
            f"Your academic-year {academic_year} fee "
            "has been automatically marked as paid."
        )
    else:
        title = "Fee Payment Recorded"
        message = (
            f"Your cash payment of ₹{instance.amount} for "
            f"{academic_year} has been recorded successfully."
        )

    transaction.on_commit(
        lambda: create_notification(
            recipient_id=student_user_id,
            category="FEES",
            title=title,
            message=message,
            target_url=reverse("my_fees"),
        )
    )



# --------------------------------------------------
# NOTICES
# Notify new active notices and edits.
# No notification for deactivation or deletion.
# --------------------------------------------------

@receiver(pre_save, sender=Notice)
def notice_pre_save(sender, instance, **kwargs):
    instance._notice_edited = False

    if not instance.pk:
        return

    old = sender.objects.filter(pk=instance.pk).first()

    if not old:
        return

    instance._notice_edited = (
        old.title != instance.title
        or old.content != instance.content
    )


@receiver(post_save, sender=Notice)
def notice_post_save(sender, instance, created, **kwargs):
    if not instance.is_active:
        return

    if not created and not getattr(instance, "_notice_edited", False):
        return

    if created:
        title = "New Campus Notice"
        message = f"A new notice has been published: {instance.title}"
    else:
        title = "Campus Notice Updated"
        message = f"The notice '{instance.title}' has been updated."

    transaction.on_commit(
        lambda: notify_all_students(
            category="NOTICE",
            title=title,
            message=message,
            target_url=reverse("notice_list"),
        )
    )


# --------------------------------------------------
# CAMPUS EVENTS
# Notify new, edited and cancelled/deleted events.
# --------------------------------------------------

@receiver(pre_save, sender=Event)
def event_pre_save(sender, instance, **kwargs):
    instance._event_edited = False

    if not instance.pk:
        return

    old = sender.objects.filter(pk=instance.pk).first()

    if not old:
        return

    fields = [
        "title",
        "description",
        "location",
        "event_date",
        "capacity",
    ]

    instance._event_edited = any(
        getattr(old, field) != getattr(instance, field)
        for field in fields
    )


@receiver(post_save, sender=Event)
def event_post_save(sender, instance, created, **kwargs):
    if created:
        title = "New Campus Event"
        message = f"A new campus event has been announced: {instance.title}"

    elif getattr(instance, "_event_edited", False):
        title = "Campus Event Updated"
        message = f"The event '{instance.title}' has been updated."

    else:
        return

    transaction.on_commit(
        lambda: notify_all_students(
            category="EVENT",
            title=title,
            message=message,
            target_url=reverse("event_list"),
        )
    )


@receiver(pre_delete, sender=Event)
def event_pre_delete(sender, instance, **kwargs):
    event_title = instance.title

    transaction.on_commit(
        lambda: notify_all_students(
            category="EVENT",
            title="Campus Event Cancelled",
            message=f"The campus event '{event_title}' has been cancelled.",
            target_url=reverse("event_list"),
        )
    )


# --------------------------------------------------
# FOOD ORDERS
# Notify only when order status changes.
# --------------------------------------------------

@receiver(pre_save, sender=FoodOrder)
def food_order_pre_save(sender, instance, **kwargs):
    instance._food_status_changed = False

    if not instance.pk:
        return

    old = sender.objects.filter(pk=instance.pk).first()

    if old and old.status != instance.status:
        instance._food_status_changed = True
        instance._old_food_status = old.status


@receiver(post_save, sender=FoodOrder)
def food_order_post_save(sender, instance, created, **kwargs):
    if created or not getattr(
        instance, "_food_status_changed", False
    ):
        return

    old_status = instance._old_food_status
    new_status = instance.status

    transaction.on_commit(
        lambda: create_notification(
            recipient_id=instance.student_id,
            category="FOOD",
            title="Food Order Status Updated",
            message=(
                f"Your food order #{instance.pk} status changed "
                f"from {old_status} to {new_status}."
            ),
            target_url=reverse("food_orders"),
        )
    )


# --------------------------------------------------
# SEMESTER PROMOTION
# Notify semester promotion and new timetable separately.
# No notifications for individual timetable entry edits.
# --------------------------------------------------

@receiver(post_save, sender=SemesterPromotionHistory)
def semester_promotion_post_save(sender, instance, created, **kwargs):
    if not created:
        return

    student = instance.student
    recipient_id = student.user_id

    old_semester = instance.from_semester
    new_semester = instance.to_semester

    # General semester promotion notification.
    transaction.on_commit(
        lambda: create_notification(
            recipient_id=recipient_id,
            category="PROMOTION",
            title="Semester Promotion",
            message=(
                f"You have been promoted from Semester "
                f"{old_semester} to Semester {new_semester}."
            ),
            target_url=reverse("academics:student_timetable"),
        )
    )

    # Separate timetable notification.
    transaction.on_commit(
        lambda: create_notification(
            recipient_id=recipient_id,
            category="TIMETABLE",
            title="New Semester Timetable",
            message=(
                f"Your Semester {new_semester} has started. "
                "Your new semester timetable is now available."
            ),
            target_url=reverse("academics:student_timetable"),
        )
    )

    # Academic year changes only after Semesters 2, 4 and 6.
    if old_semester in [2, 4, 6]:
        new_year = student.year
        old_year = new_year - 1

        transaction.on_commit(
            lambda: create_notification(
                recipient_id=recipient_id,
                category="ACADEMIC_YEAR",
                title="Academic Year Promotion",
                message=(
                    f"You have moved from Year {old_year} "
                    f"to Year {new_year}."
                ),
                target_url=reverse("academics:student_timetable"),
            )
        )
