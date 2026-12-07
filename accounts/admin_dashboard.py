
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render, redirect
from django.utils import timezone

from .models import (
    StudentProfile,
    FeeRecord,
    FeePayment,
)
from complaints.models import Complaint
from events.models import Event, EventRegistration
from notices.models import Notice


@login_required(login_url="/login/")
def admin_dashboard(request):

    # Only superusers can access Campus Admin.
    if not request.user.is_superuser:
        messages.error(
            request,
            "You do not have permission to access Campus Admin."
        )
        return redirect("home")

    today = timezone.now()

    # Student statistics.
    total_students = StudentProfile.objects.count()

    active_students = StudentProfile.objects.filter(
        user__is_active=True,
        graduated=False,
        discontinued=False,
    ).count()

    graduated_students = StudentProfile.objects.filter(
        graduated=True
    ).count()

    discontinued_students = StudentProfile.objects.filter(
        discontinued=True
    ).count()

    # Complaint statistics.
    total_complaints = Complaint.objects.count()

    submitted_complaints = Complaint.objects.filter(
        status="Submitted"
    ).count()

    in_progress_complaints = Complaint.objects.filter(
        status="In Progress"
    ).count()

    resolved_complaints = Complaint.objects.filter(
        status="Resolved"
    ).count()

    rejected_complaints = Complaint.objects.filter(
        status="Rejected"
    ).count()

    # Event statistics.
    total_events = Event.objects.count()

    upcoming_events = Event.objects.filter(
        event_date__gte=today
    ).count()

    total_event_registrations = EventRegistration.objects.count()

    # Notice statistics.
    total_notices = Notice.objects.count()

    active_notices = Notice.objects.filter(
        is_active=True
    ).count()

    inactive_notices = Notice.objects.filter(
        is_active=False
    ).count()

    # Fee statistics across all academic years.
    total_fee = (
        FeeRecord.objects.aggregate(
            total=Sum("total_fee")
        )["total"]
        or Decimal("0.00")
    )

    total_collection = (
        FeePayment.objects.aggregate(
            total=Sum("amount")
        )["total"]
        or Decimal("0.00")
    )

    pending_fee = Decimal("0.00")
    paid_fee_records = 0

    fee_records = FeeRecord.objects.prefetch_related("payments")

    for fee_record in fee_records:
        pending_fee += fee_record.pending_amount

        if fee_record.payment_status == "Paid":
            paid_fee_records += 1

    # Count students whose all assigned fee records are paid.
    student_ids = (
        FeeRecord.objects
        .values_list("student_id", flat=True)
        .distinct()
    )

    paid_students = 0

    for student_id in student_ids:
        student_records = fee_records.filter(
            student_id=student_id
        )

        if student_records.exists() and all(
            record.payment_status == "Paid"
            for record in student_records
        ):
            paid_students += 1

    # Recent activity.
    recent_students = (
        StudentProfile.objects
        .select_related("user")
        .order_by("-created_at")[:5]
    )

    recent_complaints = (
        Complaint.objects
        .select_related("student")
        .order_by("-created_at")[:5]
    )

    recent_payments = (
        FeePayment.objects
        .select_related("fee_record__student__user")
        .order_by("-created_at")[:5]
    )

    recent_notices = Notice.objects.order_by("-created_at")[:5]

    context = {
        "total_students": total_students,
        "active_students": active_students,
        "graduated_students": graduated_students,
        "discontinued_students": discontinued_students,

        "total_complaints": total_complaints,
        "submitted_complaints": submitted_complaints,
        "in_progress_complaints": in_progress_complaints,
        "resolved_complaints": resolved_complaints,
        "rejected_complaints": rejected_complaints,

        "total_events": total_events,
        "upcoming_events": upcoming_events,
        "total_event_registrations": total_event_registrations,

        "total_notices": total_notices,
        "active_notices": active_notices,
        "inactive_notices": inactive_notices,

        "total_fee": total_fee,
        "total_collection": total_collection,
        "pending_fee": pending_fee,
        "paid_students": paid_students,
        "paid_fee_records": paid_fee_records,

        "recent_students": recent_students,
        "recent_complaints": recent_complaints,
        "recent_payments": recent_payments,
        "recent_notices": recent_notices,
    }

    return render(
        request,
        "accounts/admin_dashboard.html",
        context,
    )
