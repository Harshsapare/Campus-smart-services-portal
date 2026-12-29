
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum, F
from django.utils import timezone

from .models import StudentProfile, StaffProfile, FeeRecord, FeePayment
from complaints.models import Complaint
from events.models import Event, EventRegistration
from notices.models import Notice
from academics.models import Subject
from attendance.models import AttendanceSession, AttendanceRecord
from hostel.models import HostelRequest

User = get_user_model()


def get_current_semester_display(today):
    """
    July 1 to December 15: odd semesters.
    December 16 to June 30: even semesters.
    """
    if today.month >= 7 and not (
        today.month == 12 and today.day >= 16
    ):
        return "1, 3, 5, 7"

    return "2, 4, 6, 8"


def get_year_wise_pass_percentages():
    """
    A student is included in a year's cohort if they have reached
    that year. They count as passed only if both semesters of that
    year are completely cleared, including applicable backlogs.
    """
    from academics.models import StudentAcademicRecord

    results = {}

    for academic_year in range(1, 5):
        first_semester = (academic_year - 1) * 2 + 1
        second_semester = first_semester + 1

        students = (
            StudentProfile.objects
            .filter(year__gte=academic_year)
            .select_related("academic_record")
        )

        total_students = 0
        passed_students = 0

        for student in students:
            try:
                academic_record = student.academic_record
            except StudentAcademicRecord.DoesNotExist:
                continue

            if academic_record.current_semester < second_semester:
                continue

            total_students += 1

            first_summary = academic_record.get_semester_summary(
                first_semester
            )
            second_summary = academic_record.get_semester_summary(
                second_semester
            )

            if (
                first_summary["is_passed"]
                and second_summary["is_passed"]
            ):
                passed_students += 1

        percentage = (
            round((passed_students / total_students) * 100, 2)
            if total_students else 0
        )

        results[academic_year] = {
            "total": total_students,
            "passed": passed_students,
            "percentage": percentage,
        }

    return results


def get_year_wise_attendance_percentages():
    """
    Calculate attendance using conducted sessions and attendance
    records marked PRESENT or ABSENT.
    """
    results = {}

    for academic_year in range(1, 5):
        first_semester = (academic_year - 1) * 2 + 1
        second_semester = first_semester + 1

        sessions = AttendanceSession.objects.filter(
            calendar__semester__in=[
                first_semester,
                second_semester,
            ],
            status="CONDUCTED",
        )

        records = AttendanceRecord.objects.filter(
            session__in=sessions,
            status__in=["PRESENT", "ABSENT"],
        )

        total_records = records.count()
        present_records = records.filter(
            status="PRESENT"
        ).count()

        percentage = (
            round((present_records / total_records) * 100, 2)
            if total_records else 0
        )

        results[academic_year] = {
            "total": total_records,
            "present": present_records,
            "percentage": percentage,
        }

    return results


def account_counts(request):

    # Only calculate dashboard statistics on the Admin homepage.
    if (
        request.path != "/admin/"
        or not request.user.is_authenticated
        or not request.user.is_staff
    ):
        return {}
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

    department_staff_counts = (
        StaffProfile.objects
        .values("department")
        .annotate(total=Count("id"))
        .order_by("department")
    )

    context = {
        "total_admin_accounts": User.objects.filter(
            is_superuser=True
        ).count(),

        "total_student_accounts": StudentProfile.objects.count(),

        "total_staff_accounts": StaffProfile.objects.count(),

        "department_counts": department_counts,
        "year_counts": year_counts,
        "department_staff_counts": department_staff_counts,
    }

    # Load detailed dashboard statistics only on the Django Admin homepage.
    if (
        request.path == "/admin/"
        and request.user.is_authenticated
        and request.user.is_staff
    ):
        today = timezone.localdate()

        # Academic Overview
        current_semester = get_current_semester_display(today)

        total_subjects = Subject.objects.filter(
            regulation="R23",
            is_active=True,
        ).count()

        passed_students_by_year = get_year_wise_pass_percentages()
        attendance_by_year = get_year_wise_attendance_percentages()

        context.update({
            "current_semester": current_semester,
            "total_subjects": total_subjects,
            "passed_students_by_year": passed_students_by_year,
            "attendance_by_year": attendance_by_year,
        })

        # Student statistics
        context.update({
            "total_students": StudentProfile.objects.count(),
            "active_students": StudentProfile.objects.filter(
                user__is_active=True,
                graduated=False,
            ).count(),
            "graduated_students": StudentProfile.objects.filter(
                graduated=True
            ).count(),
        })

        # Complaint statistics
        context.update({
            "total_complaints": Complaint.objects.count(),
            "submitted_complaints": Complaint.objects.filter(
                status="Submitted"
            ).count(),
            "in_progress_complaints": Complaint.objects.filter(
                status="In Progress"
            ).count(),
            "resolved_complaints": Complaint.objects.filter(
                status="Resolved"
            ).count(),
            "rejected_complaints": Complaint.objects.filter(
                status="Rejected"
            ).count(),
        })

        # Hostel statistics - count all existing hostel requests
        hostel_requests = HostelRequest.objects.all()

        total_hostel_applications = hostel_requests.count()

        pending_hostel_applications = hostel_requests.filter(
            status__in=["Submitted", "In Progress"]
        ).count()

        approved_hostel_applications = hostel_requests.filter(
            status="Resolved"
        ).count()

        total_hostel_allocations = hostel_requests.filter(
            hostel_number__isnull=False,
            floor__isnull=False,
        ).exclude(
            room_number=""
        ).count()

        context.update({
            "total_hostel_applications": total_hostel_applications,
            "pending_hostel_applications": pending_hostel_applications,
            "approved_hostel_applications": approved_hostel_applications,
            "total_hostel_allocations": total_hostel_allocations,
        })

        # Event statistics
        context.update({
            "total_events": Event.objects.count(),
            "upcoming_events": Event.objects.filter(
                event_date__gte=today
            ).count(),
            "total_event_registrations": EventRegistration.objects.count(),
        })

        # Notice statistics
        total_notices = Notice.objects.count()
        published_notices = Notice.objects.filter(
            is_active=True
        ).count()
        draft_notices = Notice.objects.filter(
            is_active=False
        ).count()

        context.update({
            "total_notices": total_notices,
            "published_notices": published_notices,
            "draft_notices": draft_notices,
            "active_notices": published_notices,
            "inactive_notices": draft_notices,
        })

        # Current and future academic year fee records
        fee_records = (
            FeeRecord.objects
            .filter(academic_year__gte=F("student__year"))
            .select_related("student", "student__user")
            .prefetch_related("payments")
            .order_by("student__student_id", "academic_year")
        )

        total_fee = (
            fee_records.aggregate(
                total=Sum("total_fee")
            )["total"] or Decimal("0.00")
        )

        total_collection = (
            FeePayment.objects
            .filter(status="CONFIRMED")
            .exclude(
                reference__startswith="SYSTEM_PREVIOUS_YEAR_CREDIT_"
            )
            .aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )

        pending_fee = Decimal("0.00")
        paid_fee_records = 0
        student_fee_status = {}

        for fee_record in fee_records:
            pending_fee += fee_record.pending_amount

            if fee_record.payment_status == "Paid":
                paid_fee_records += 1

            student_id = fee_record.student_id
            student_fee_status.setdefault(student_id, []).append(
                fee_record.payment_status
            )

        paid_students = sum(
            1
            for statuses in student_fee_status.values()
            if statuses and all(status == "Paid" for status in statuses)
        )

        context.update({
            "total_fee": total_fee,
            "total_collection": total_collection,
            "pending_fee": pending_fee,
            "paid_students": paid_students,
            "paid_fee_records": paid_fee_records,
        })

        # Recent activity
        context.update({
            "recent_students": (
                StudentProfile.objects
                .select_related("user")
                .order_by("-created_at")[:5]
            ),

            "recent_complaints": (
                Complaint.objects
                .select_related("student")
                .order_by("-created_at")[:5]
            ),

            "recent_payments": (
                FeePayment.objects
                .filter(
                    status="CONFIRMED",
                    fee_record__academic_year__gte=F(
                        "fee_record__student__year"
                    ),
                )
                .select_related("fee_record__student__user")
                .order_by("-created_at")[:5]
            ),

            "recent_notices": Notice.objects.order_by(
                "-created_at"
            )[:5],
        })

    return context
