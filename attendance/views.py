
from datetime import date
from academics.models import Subject
from django.contrib import admin, messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from attendance.services import (
    ensure_semester_calendars_for_student,
    get_semester_calendar_dates,
)

from accounts.models import StudentProfile, StaffProfile
from academics.models import Timetable
from notifications.models import Notification

from .models import (
    SemesterCalendar,
    AttendanceSession,
    AttendanceRecord,
)


# ============================================================
# GENERAL ATTENDANCE HELPERS
# ============================================================

def get_current_semester_type(today=None):
    today = today or timezone.localdate()

    if (today.month, today.day) >= (7, 1) and (
        today.month, today.day
    ) <= (12, 15):
        return "ODD"

    return "EVEN"


def get_current_academic_year(today=None):
    today = today or timezone.localdate()

    if today.month >= 7:
        start_year = today.year
    else:
        start_year = today.year - 1

    return start_year, start_year + 1


def create_semester_calendars():
    today = timezone.localdate()
    start_year, end_year = get_current_academic_year(today)

    academic_year = f"{start_year}-{end_year}"

    for semester in range(1, 9):
        if semester in (1, 3, 5, 7):
            start_date = date(start_year, 7, 1)
            end_date = date(start_year, 12, 15)
        else:
            start_date = date(start_year, 12, 16)
            end_date = date(end_year, 6, 30)

        SemesterCalendar.objects.get_or_create(
            semester=semester,
            academic_year=academic_year,
            defaults={
                "start_date": start_date,
                "end_date": end_date,
                "is_active": True,
            },
        )


def get_attendance_access(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    if not is_admin and not staff_profile:
        raise PermissionDenied(
            "You do not have permission to manage attendance."
        )

    return staff_profile, is_admin


def get_admin_attendance_context(request, title):
    return {
        **admin.site.each_context(request),
        "title": title,
    }


def check_admin_attendance_access(request):
    _, is_admin = get_attendance_access(request)

    if not is_admin:
        raise PermissionDenied(
            "Only administrators can view attendance records."
        )


# ============================================================
# STAFF ATTENDANCE MARKING
# ============================================================

@login_required
@require_http_methods(["GET", "POST"])
def staff_mark_attendance(request):

    staff_profile, is_admin = get_attendance_access(request)

    create_semester_calendars()

    today = timezone.localdate()
    selected_date = today
    today_weekday = today.weekday()

    semester_type = get_current_semester_type(today)
    start_year, end_year = get_current_academic_year(today)
    academic_year = f"{start_year}-{end_year}"

    students_queryset = StudentProfile.objects.filter(
        graduated=False,
        academic_record__isnull=False,
    ).select_related(
        "user",
        "academic_record",
    )

    if not is_admin:
        students_queryset = students_queryset.filter(
            department=staff_profile.department
        )

    if semester_type == "ODD":
        allowed_semesters = [1, 3, 5, 7]
    else:
        allowed_semesters = [2, 4, 6, 8]

    year_numbers = [1, 2, 3, 4]

    year_options = [
        {
            "number": year,
            "label": (
                f"{year}"
                f"{'st' if year == 1 else 'nd' if year == 2 else 'rd' if year == 3 else 'th'} Year"
            ),
        }
        for year in year_numbers
    ]

    selected_year_value = (
        request.POST.get("year")
        or request.GET.get("year")
        or ""
    )

    try:
        selected_year = int(selected_year_value)
    except (ValueError, TypeError):
        selected_year = None

    if selected_year not in year_numbers:
        selected_year = None

    if selected_year is None:

        context = {
            "year_options": year_options,
            "academic_year": academic_year,
            "today": today,
            "is_admin": is_admin,
        }

        return render(
            request,
            "attendance/staff_attendance/staff_attendance_year.html",
            context,
        )

    semester_number = (
        selected_year * 2 - 1
        if semester_type == "ODD"
        else selected_year * 2
    )

    semester_options = [
        {
            "number": semester_number,
            "label": f"Semester {semester_number}",
        }
    ]

    selected_semester_value = (
        request.POST.get("semester")
        or request.GET.get("semester")
        or ""
    )

    try:
        selected_semester = int(selected_semester_value)
    except (ValueError, TypeError):
        selected_semester = None

    if selected_semester != semester_number:
        selected_semester = semester_number

    calendars = SemesterCalendar.objects.filter(
        is_active=True,
        academic_year=academic_year,
        semester__in=allowed_semesters,
    ).order_by("semester")

    selected_calendar = calendars.filter(
        semester=selected_semester
    ).first()

    selected_timetable_id = (
        request.POST.get("timetable_id")
        or request.GET.get("timetable_id")
    )

    timetables = Timetable.objects.filter(
        timetable_type__in=[
            "CLASS",
            "PROJECT",
            "INTERNSHIP",
        ]
    ).select_related(
        "subject",
    )

    if not is_admin:
        timetables = timetables.filter(
            department=staff_profile.department
        )

    selected_timetable = None
    timetable_options = timetables.none()

    if selected_calendar:

        if selected_calendar.semester == 8:
            allowed_timetable_types = [
                "PROJECT",
                "INTERNSHIP",
            ]
        else:
            allowed_timetable_types = ["CLASS"]

        timetable_options = timetables.filter(
            semester=selected_calendar.semester,
            day=today_weekday,
            timetable_type__in=allowed_timetable_types,
        ).order_by(
            "timetable_type",
            "period",
            "start_time",
        )

    if selected_timetable_id:
        selected_timetable = timetable_options.filter(
            pk=selected_timetable_id
        ).first()

    students = []
    student_rows = []
    session = None
    session_cancelled = False
    no_students_available = False

    if selected_timetable and selected_calendar:

        students = list(
            students_queryset.filter(
                department=selected_timetable.department,
                academic_record__current_semester=selected_calendar.semester,
            ).order_by(
                "student_id"
            )
        )

        if not students:
            no_students_available = True

        session = AttendanceSession.objects.filter(
            timetable=selected_timetable,
            session_date=today,
        ).first()

        if session and session.status == "CANCELLED":
            session_cancelled = True

            messages.error(
                request,
                "This attendance session has been cancelled.",
            )

        existing_records = {}

        if session:
            existing_records = {
                record.student_id: record
                for record in AttendanceRecord.objects.filter(
                    session=session,
                    student__in=students,
                )
            }

        for student in students:

            record = existing_records.get(student.pk)

            student_rows.append({
                "student": student,
                "record": record,
                "is_present": (
                    record.status == "PRESENT"
                    if record else False
                ),
                "is_absent": (
                    record.status == "ABSENT"
                    if record else False
                ),
                "status_display": (
                    record.get_status_display()
                    if record else "Not marked"
                ),
            })

    # Save attendance using explicit PRESENT / ABSENT selections.
    if (
        request.method == "POST"
        and selected_timetable
        and selected_calendar
        and students
        and not session_cancelled
    ):

        if not (
            selected_calendar.start_date
            <= today
            <= selected_calendar.end_date
        ):
            messages.error(
                request,
                "Today's date is outside the semester dates.",
            )

            return redirect(
                f"{request.path}?year={selected_year}"
                f"&semester={selected_semester}"
                f"&timetable_id={selected_timetable.pk}"
            )

        attendance_statuses = {}

        for student in students:

            status = request.POST.get(
                f"attendance_{student.pk}",
                "",
            )

            if status not in ["PRESENT", "ABSENT"]:
                messages.error(
                    request,
                    "Please select Present or Absent for every student.",
                )

                return redirect(
                    f"{request.path}?year={selected_year}"
                    f"&semester={selected_semester}"
                    f"&timetable_id={selected_timetable.pk}"
                )

            attendance_statuses[student.pk] = status

        with transaction.atomic():

            session, created = AttendanceSession.objects.get_or_create(
                timetable=selected_timetable,
                session_date=today,
                defaults={
                    "calendar": selected_calendar,
                    "status": "SCHEDULED",
                },
            )

            if session.calendar_id != selected_calendar.pk:

                messages.error(
                    request,
                    "The existing attendance session belongs to another calendar.",
                )

                return redirect(
                    f"{request.path}?year={selected_year}"
                    f"&semester={selected_semester}"
                    f"&timetable_id={selected_timetable.pk}"
                )

            if session.status == "CANCELLED":

                messages.error(
                    request,
                    "Cancelled sessions cannot receive attendance.",
                )

                return redirect(
                    f"{request.path}?year={selected_year}"
                    f"&semester={selected_semester}"
                    f"&timetable_id={selected_timetable.pk}"
                )

            if selected_timetable.timetable_type == "CLASS":
                activity_name = (
                    selected_timetable.subject.subject_name
                )
            else:
                activity_name = (
                    selected_timetable.title
                    or selected_timetable.subject.subject_name
                )

            activity_type = (
                selected_timetable.get_timetable_type_display()
            )

            for student in students:

                new_status = attendance_statuses[student.pk]

                record = AttendanceRecord.objects.filter(
                    session=session,
                    student=student,
                ).first()

                notification_title = None

                if record:

                    old_status = record.status

                    record.status = new_status
                    record.source = "STAFF"
                    record.marked_by = request.user
                    record.marked_at = timezone.now()
                    record.save()

                    if old_status != new_status:
                        notification_title = "Attendance Updated"

                else:

                    AttendanceRecord.objects.create(
                        session=session,
                        student=student,
                        status=new_status,
                        source="STAFF",
                        marked_by=request.user,
                        marked_at=timezone.now(),
                    )

                    notification_title = "Attendance Submitted"

                if notification_title:

                    Notification.objects.create(
                        recipient=student.user,
                        category="ATTENDANCE",
                        title=notification_title,
                        message=(
                            f"Your attendance for "
                            f"{activity_name} ({activity_type}) "
                            f"on {today.strftime('%d %b %Y')} "
                            f"has been marked {new_status}."
                        ),
                        target_url="/attendance/my-attendance/",
                    )

            session.status = "CONDUCTED"
            session.save()

        messages.success(
            request,
            "Attendance submitted successfully.",
        )

        return redirect(
            f"{request.path}?year={selected_year}"
            f"&semester={selected_semester}"
            f"&timetable_id={selected_timetable.pk}"
        )

    context = {
        "year_options": year_options,
        "selected_year": selected_year,
        "semester_options": semester_options,
        "selected_semester": selected_semester,
        "semester_type": semester_type,
        "academic_year": academic_year,
        "selected_calendar": selected_calendar,
        "selected_timetable": selected_timetable,
        "selected_date": selected_date,
        "today": today,
        "timetable_options": timetable_options,
        "student_rows": student_rows,
        "is_admin": is_admin,
        "session_cancelled": session_cancelled,
        "no_students_available": no_students_available,
    }

    if selected_timetable:
        return render(
            request,
            "attendance/staff_attendance/staff_attendance_take.html",
            context,
        )

    return render(
        request,
        "attendance/staff_attendance/staff_attendance_mark.html",
        context,
    )



# ============================================================
# STUDENT ATTENDANCE
# ============================================================

def get_student_attendance_context(request, allow_semester_selection=True,
                                   apply_date_filter=False):

    student = StudentProfile.objects.filter(
        user=request.user
    ).first()

    if not student:
        raise PermissionDenied(
            "Student attendance is available only to student accounts."
        )

    academic_record = getattr(student, "academic_record", None)

    if not academic_record:
        return {
            "student": student,
            "attendance_available": False,
        }

    current_semester = academic_record.current_semester

    ensure_semester_calendars_for_student(student)

    if allow_semester_selection:
        selected_semester_value = request.GET.get(
            "semester",
            str(current_semester),
        )
    else:
        selected_semester_value = str(current_semester)

    try:
        semester = int(selected_semester_value)
    except (ValueError, TypeError):
        semester = current_semester

    if semester < 1 or semester > current_semester:
        semester = current_semester

    semester_options = [
        {
            "number": number,
            "label": f"Semester {number}",
        }
        for number in range(1, current_semester + 1)
    ]

    academic_year, calendar_start, calendar_end = (
        get_semester_calendar_dates(
            student.admission_year,
            semester,
        )
    )

    calendar = SemesterCalendar.objects.filter(
        semester=semester,
        academic_year=academic_year,
    ).first()

    if calendar is None:
        return {
            "student": student,
            "attendance_available": False,
            "semester": semester,
            "current_semester": current_semester,
            "semester_options": semester_options,
        }

    if semester == 8:
        allowed_types = ["PROJECT", "INTERNSHIP"]
    else:
        allowed_types = ["CLASS"]

    sessions = AttendanceSession.objects.filter(
        calendar=calendar,
        timetable__department=student.department,
        timetable__timetable_type__in=allowed_types,
        records__student=student,
    ).select_related(
        "timetable__subject",
        "calendar",
    ).distinct()

    all_records = AttendanceRecord.objects.filter(
        student=student,
        session__in=sessions,
    ).select_related(
        "session__timetable__subject",
        "session__calendar",
    )

    from_date_value = request.GET.get("from_date", "")
    to_date_value = request.GET.get("to_date", "")

    date_filter_error = False

    if apply_date_filter:

        from_date = None
        to_date = None

        if from_date_value:
            try:
                from_date = date.fromisoformat(from_date_value)
            except (ValueError, TypeError):
                date_filter_error = True

        if to_date_value:
            try:
                to_date = date.fromisoformat(to_date_value)
            except (ValueError, TypeError):
                date_filter_error = True

        if from_date and to_date and from_date > to_date:
            date_filter_error = True
            from_date = None
            to_date = None

        if from_date:
            all_records = all_records.filter(
                session__session_date__gte=from_date
            )

        if to_date:
            all_records = all_records.filter(
                session__session_date__lte=to_date
            )

    records = all_records.filter(
        status__in=["PRESENT", "ABSENT"],
    ).order_by(
        "-session__session_date",
        "session__timetable__period",
    )

    totals = records.aggregate(
        total=Count("id"),
        present=Count("id", filter=Q(status="PRESENT")),
        absent=Count("id", filter=Q(status="ABSENT")),
    )

    total_classes = totals["total"] or 0
    present_classes = totals["present"] or 0
    absent_classes = totals["absent"] or 0

    percentage = (
        present_classes / total_classes * 100
        if total_classes else 0
    )

    required_classes = 0

    if total_classes and percentage < 75:
        required_classes = max(
            0,
            (3 * total_classes) - (4 * present_classes),
        )

    subject_summary = records.values(
        "session__timetable__timetable_type",
        "session__timetable__title",
        "session__timetable__subject__subject_code",
        "session__timetable__subject__subject_name",
    ).annotate(
        total_classes=Count("id"),
        present_classes=Count(
            "id",
            filter=Q(status="PRESENT"),
        ),
        absent_classes=Count(
            "id",
            filter=Q(status="ABSENT"),
        ),
    ).order_by(
        "session__timetable__timetable_type",
        "session__timetable__subject__subject_name",
        "session__timetable__title",
    )

    for item in subject_summary:

        timetable_type = item[
            "session__timetable__timetable_type"
        ]

        if timetable_type == "PROJECT":
            item["subject"] = (
                item["session__timetable__title"]
                or item["session__timetable__subject__subject_name"]
                or "Project Work"
            )

        elif timetable_type == "INTERNSHIP":
            item["subject"] = (
                item["session__timetable__title"]
                or item["session__timetable__subject__subject_name"]
                or "Internship"
            )

        else:
            item["subject"] = (
                item["session__timetable__subject__subject_name"]
                or "Regular Class"
            )

        item["percentage"] = (
            item["present_classes"] / item["total_classes"] * 100
            if item["total_classes"] else 0
        )

    return {
        "student": student,
        "attendance_available": True,
        "semester": semester,
        "current_semester": current_semester,
        "semester_options": semester_options,
        "from_date": from_date_value,
        "to_date": to_date_value,
        "date_filter_error": date_filter_error,
        "records": records,
        "total_classes": total_classes,
        "present_classes": present_classes,
        "absent_classes": absent_classes,
        "percentage": round(percentage, 2),
        "required_classes": required_classes,
        "subject_summary": subject_summary,
        "calendar_start": calendar_start,
        "calendar_end": calendar_end,
    }


# ============================================================
# STUDENT PAGE 1 - ATTENDANCE OVERVIEW
# ============================================================

@login_required
@require_http_methods(["GET"])
def my_attendance(request):

    context = get_student_attendance_context(
        request,
        allow_semester_selection=False,
    )

    return render(
        request,
        "attendance/student_attendance/my_attendance.html",
        context,
    )


# ============================================================
# STUDENT PAGE 2 - ATTENDANCE HISTORY
# ============================================================

@login_required
@require_http_methods(["GET"])
def attendance_history(request):

    context = get_student_attendance_context(
        request,
        allow_semester_selection=True,
        apply_date_filter=True,
    )

    # Records per page: default 10, allowed 10 / 50 / 100
    allowed_page_sizes = [10, 50, 100]

    try:
        per_page = int(request.GET.get("per_page", 10))
    except (ValueError, TypeError):
        per_page = 10

    if per_page not in allowed_page_sizes:
        per_page = 10

    # Paginate only the attendance history records
    if context.get("attendance_available"):
        paginator = Paginator(
            context["records"],
            per_page,
        )

        page_obj = paginator.get_page(
            request.GET.get("page", 1)
        )

        context.update({
            "page_obj": page_obj,
            "records": page_obj.object_list,
            "per_page": per_page,
            "page_sizes": allowed_page_sizes,
        })

    return render(
        request,
        "attendance/student_attendance/attendance_history.html",
        context,
    )


# ============================================================
# STUDENT PAGE 3 - SEMESTER ATTENDANCE
# ============================================================

@login_required
@require_http_methods(["GET"])
def semester_attendance(request):

    context = get_student_attendance_context(
        request,
        allow_semester_selection=True,
    )

    return render(
        request,
        "attendance/student_attendance/semester_attendance.html",
        context,
    )




# ============================================================
# ADMIN ATTENDANCE FILTER HELPERS
# ============================================================

def get_admin_attendance_records(request):
    records = AttendanceRecord.objects.select_related(
        "student__user",
        "session__calendar",
        "session__timetable__subject",
    ).order_by(
        "-session__session_date",
        "student__student_id",
    )

    department = request.GET.get("department", "").strip()
    academic_year = request.GET.get("academic_year", "").strip()
    semester = request.GET.get("semester", "").strip()
    attendance_date = request.GET.get("attendance_date", "").strip()
    status = request.GET.get("status", "").strip()
    search = request.GET.get("search", "").strip()

    if department:
        records = records.filter(
            session__timetable__department=department
        )

    if academic_year:
        records = records.filter(
            session__calendar__academic_year=academic_year
        )

    if semester:
        records = records.filter(
            session__calendar__semester=semester
        )

    if attendance_date:
        records = records.filter(
            session__session_date=attendance_date
        )

    if status:
        records = records.filter(status=status)

    if search:
        records = records.filter(
            Q(student__student_id__icontains=search)
            | Q(student__user__username__icontains=search)
            | Q(student__user__first_name__icontains=search)
            | Q(student__user__last_name__icontains=search)
            | Q(session__timetable__subject__subject_code__icontains=search)
            | Q(session__timetable__subject__subject_name__icontains=search)
            | Q(session__timetable__title__icontains=search)
        )

    return records



# ============================================================
# MANAGE ATTENDANCE - PAGE 1
# DEPARTMENT SELECTION
# ============================================================

@login_required
@require_http_methods(["GET"])
def manage_attendance_departments(request):

    check_admin_attendance_access(request)

    department_order = ["CSE", "ECE", "EEE", "CVL", "MEC", "CHE"]

    department_names = {
        "CSE": "Computer Science and Engineering",
        "ECE": "Electronics and Communication Engineering",
        "EEE": "Electrical and Electronics Engineering",
        "CVL": "Civil Engineering",
        "MEC": "Mechanical Engineering",
        "CHE": "Chemical Engineering",
    }

    department_counts = {
        item["department"]: item["student_count"]
        for item in StudentProfile.objects.filter(
            academic_record__isnull=False
        )
        .values("department")
        .annotate(student_count=Count("id"))
    }

    department_cards = []

    for department in department_order:

        if department in department_counts:

            department_cards.append({
                "name": department,
                "full_name": department_names[department],
                "student_count": department_counts[department],
                "url": reverse(
                    "attendance:manage_attendance_years",
                    kwargs={
                        "department": department,
                    },
                ),
            })

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Departments",
    )

    context.update({
        "departments": department_cards,
    })

    return render(
        request,
        "admin/attendance/manage_attendance_departments.html",
        context,
    )


# ============================================================
# MANAGE ATTENDANCE - PAGE 2
# YEAR SELECTION
# ============================================================

@login_required
@require_http_methods(["GET"])
def manage_attendance_years(request, department):

    check_admin_attendance_access(request)

    students = StudentProfile.objects.filter(
        department=department,
        academic_record__isnull=False,
    )

    if not students.exists():
        raise PermissionDenied("Invalid department.")

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    year_cards = []

    for year_number, year_name in year_names.items():

        first_semester = year_number * 2 - 1
        last_semester = year_number * 2

        student_count = students.filter(
            academic_record__current_semester__range=(
                first_semester,
                last_semester,
            )
        ).count()

        year_cards.append({
            "number": year_number,
            "label": year_name,
            "student_count": student_count,
            "url": reverse(
                "attendance:manage_attendance_options",
                kwargs={
                    "department": department,
                    "year": year_number,
                },
            ),
        })

    context = get_admin_attendance_context(
        request,
        f"Manage Attendance - {department}",
    )

    context.update({
        "department_name": department,
        "years": year_cards,
        "back_url": reverse("admin_manage_attendance"),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_years.html",
        context,
    )


# ============================================================
# MANAGE ATTENDANCE - PAGE 3
# CHOOSE MANAGEMENT MODE
# ============================================================

@login_required
@require_http_methods(["GET"])
def manage_attendance_options(request, department, year):

    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names:
        raise PermissionDenied("Invalid academic year.")

    students = StudentProfile.objects.filter(
        department=department,
        academic_record__isnull=False,
        academic_record__current_semester__range=(
            year * 2 - 1,
            year * 2,
        ),
    )

    if not students.exists():
        raise PermissionDenied("No students found for this year.")

    current_semester = students.aggregate(
        semester=Count("academic_record__current_semester")
    )["semester"]

    semester_values = list(
        students.values_list(
            "academic_record__current_semester",
            flat=True,
        ).distinct()
    )

    semester = max(semester_values) if semester_values else None

    if semester is None:
        raise PermissionDenied("No current semester found.")

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Options",
    )

    context.update({
        "department_name": department,
        "year_name": year_names[year],
        "semester": semester,
        "back_url": reverse(
            "attendance:manage_attendance_years",
            kwargs={"department": department},
        ),
        "current_semester_url": reverse(
            "attendance:manage_attendance_subjects",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
        "all_semesters_url": reverse(
            "attendance:manage_attendance_all_students",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_options.html",
        context,
    )


# ============================================================
# MANAGE ATTENDANCE - PAGE 4
# CURRENT SEMESTER SUBJECTS
# ============================================================

@login_required
@require_http_methods(["GET"])
def manage_attendance_subjects(request, department, year):

    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names:
        raise PermissionDenied("Invalid academic year.")

    students = StudentProfile.objects.filter(
        department=department,
        graduated=False,
        academic_record__isnull=False,
        academic_record__current_semester__range=(
            year * 2 - 1,
            year * 2,
        ),
    )

    if not students.exists():
        raise PermissionDenied("No students found for this year.")

    semesters = list(
        students.values_list(
            "academic_record__current_semester",
            flat=True,
        ).distinct()
    )

    semester = max(semesters) if semesters else None

    if semester is None:
        raise PermissionDenied("No current semester found.")

    today = timezone.localdate()

    if semester == 8:
        allowed_types = ["PROJECT", "INTERNSHIP"]
    else:
        allowed_types = ["CLASS"]

    timetables = Timetable.objects.filter(
        department=department,
        semester=semester,
        day=today.weekday(),
        timetable_type__in=allowed_types,
    ).select_related(
        "subject",
    ).order_by(
        "period",
        "start_time",
    )

    subject_cards = []

    for timetable in timetables:

        subject_cards.append({
            "subject_code": timetable.subject.subject_code,
            "subject_name": (
                timetable.title
                if timetable.timetable_type != "CLASS"
                and timetable.title
                else timetable.subject.subject_name
            ),
            "url": reverse(
                "attendance:manage_attendance_students",
                kwargs={
                    "department": department,
                    "year": year,
                    "timetable_id": timetable.pk,
                },
            ),
        })

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Current Semester Subjects",
    )

    context.update({
        "department_name": department,
        "year_name": year_names[year],
        "semester": semester,
        "subjects": subject_cards,
        "back_url": reverse(
            "attendance:manage_attendance_options",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_subjects.html",
        context,
    )


# ============================================================
# MANAGE ATTENDANCE - PAGE 5
# TODAY'S ATTENDANCE STUDENT LIST
# ============================================================

@login_required
@require_http_methods(["GET", "POST"])
def manage_attendance_students(
    request,
    department,
    year,
    timetable_id,
):

    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names:
        raise PermissionDenied("Invalid academic year.")

    today = timezone.localdate()

    timetable = get_object_or_404(
        Timetable.objects.select_related("subject"),
        pk=timetable_id,
        department=department,
        day=today.weekday(),
    )

    semester = timetable.semester

    if (semester + 1) // 2 != year:
        raise PermissionDenied("Invalid timetable semester.")

    if semester == 8:
        if timetable.timetable_type not in ["PROJECT", "INTERNSHIP"]:
            raise PermissionDenied("Invalid Semester 8 activity.")
    else:
        if timetable.timetable_type != "CLASS":
            raise PermissionDenied("Invalid timetable activity.")

    students = list(
        StudentProfile.objects.filter(
            department=department,
            graduated=False,
            academic_record__isnull=False,
            academic_record__current_semester=semester,
        ).select_related(
            "user",
            "academic_record",
        ).order_by("student_id")
    )

    calendar = SemesterCalendar.objects.filter(
        semester=semester,
        start_date__lte=today,
        end_date__gte=today,
        is_active=True,
    ).first()

    if not calendar:
        raise PermissionDenied(
            "No active semester calendar exists for today's date."
        )

    session = AttendanceSession.objects.filter(
        timetable=timetable,
        session_date=today,
    ).first()

    if session and session.calendar_id != calendar.pk:
        raise PermissionDenied(
            "The existing session belongs to another semester calendar."
        )

    if session and session.status == "CANCELLED":
        raise PermissionDenied(
            "This attendance session has been cancelled."
        )

    existing_records = {}

    if session:
        existing_records = {
            record.student_id: record
            for record in AttendanceRecord.objects.filter(
                session=session,
                student__in=students,
            )
        }

    if request.method == "POST":

        valid_statuses = {
            "PENDING",
            "PRESENT",
            "ABSENT",
        }

        submitted_statuses = {}

        for student in students:

            field_name = f"status_{student.pk}"
            new_status = request.POST.get(field_name)

            if new_status not in valid_statuses:
                messages.error(
                    request,
                    f"Invalid attendance status for {student.student_id}.",
                )
                return redirect(request.path)

            submitted_statuses[student.pk] = new_status

        with transaction.atomic():

            session, created = AttendanceSession.objects.get_or_create(
                timetable=timetable,
                session_date=today,
                defaults={
                    "calendar": calendar,
                    "status": "SCHEDULED",
                },
            )

            if session.calendar_id != calendar.pk:
                raise PermissionDenied(
                    "The existing session belongs to another calendar."
                )

            if session.status == "CANCELLED":
                raise PermissionDenied(
                    "Cancelled sessions cannot receive attendance."
                )

            for student in students:

                record = AttendanceRecord.objects.filter(
                    session=session,
                    student=student,
                ).first()

                new_status = submitted_statuses[student.pk]

                if record:
                    record.status = new_status
                    record.source = "STAFF"
                    record.marked_by = request.user
                    record.marked_at = timezone.now()
                    record.save()
                else:
                    AttendanceRecord.objects.create(
                        session=session,
                        student=student,
                        status=new_status,
                        source="STAFF",
                        marked_by=request.user,
                        marked_at=timezone.now(),
                    )

        messages.success(
            request,
            "Today's attendance has been saved successfully.",
        )

        return redirect(request.path)

    existing_records = {}

    if session:
        existing_records = {
            record.student_id: record
            for record in AttendanceRecord.objects.filter(
                session=session,
                student__in=students,
            )
        }

    student_rows = []

    for student in students:

        record = existing_records.get(student.pk)

        student_rows.append({
            "id": student.pk,
            "student_id": student.student_id,
            "student_name": student.user.get_full_name()
            or student.user.username,
            "status": record.status if record else "PENDING",
        })

    subject_name = (
        timetable.title
        if timetable.timetable_type != "CLASS" and timetable.title
        else timetable.subject.subject_name
    )

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Today's Student List",
    )

    context.update({
        "back_url": reverse(
            "attendance:manage_attendance_subjects",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
        "department_name": department,
        "year_name": year_names[year],
        "semester": semester,
        "subject_name": subject_name,
        "attendance_date": today,
        "students": student_rows,
    })

    return render(
        request,
        "admin/attendance/manage_attendance_students.html",
        context,
    )



@login_required
@require_http_methods(["GET"])
def manage_attendance_all_students(request, department, year):
    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names:
        raise PermissionDenied("Invalid academic year.")

    students = StudentProfile.objects.filter(
        department=department,
        graduated=False,
        academic_record__isnull=False,
        academic_record__current_semester__range=(
            year * 2 - 1,
            year * 2,
        ),
    ).select_related(
        "user",
        "academic_record",
    ).order_by("student_id")

    student_rows = []

    for student in students:
        student_rows.append({
            "student": student,
            "url": reverse(
                "attendance:manage_attendance_semesters",
                kwargs={
                    "department": department,
                    "year": year,
                    "student_id": student.pk,
                },
            ),
        })

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - All Students",
    )

    context.update({
        "department_name": department,
        "year_name": year_names[year],
        "students": student_rows,
        "back_url": reverse(
            "attendance:manage_attendance_options",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_all_students.html",
        context,
    )



@login_required
@require_http_methods(["GET"])
def manage_attendance_semesters(request, department, year, student_id):
    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names:
        raise PermissionDenied("Invalid academic year.")

    student = get_object_or_404(
        StudentProfile.objects.select_related(
            "user",
            "academic_record",
        ),
        pk=student_id,
        department=department,
        graduated=False,
        academic_record__isnull=False,
    )

    if (student.academic_record.current_semester + 1) // 2 != year:
        raise PermissionDenied("Student does not belong to this academic year.")

    semesters = []

    for semester in range(1, student.academic_record.current_semester + 1):
        semesters.append({
            "number": semester,
            "url": reverse(
                "attendance:manage_attendance_semester_detail",
                kwargs={
                    "department": department,
                    "year": year,
                    "student_id": student.pk,
                    "semester": semester,
                },
            ),
        })

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Semester Selection",
    )

    context.update({
        "student": student,
        "department_name": department,
        "year_name": year_names[year],
        "semesters": semesters,
        "back_url": reverse(
            "attendance:manage_attendance_all_students",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_semesters.html",
        context,
    )




@login_required
@require_http_methods(["GET"])
def manage_attendance_semester_detail(
    request, department, year, student_id, semester
):
    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names or semester < 1 or semester > 8:
        raise PermissionDenied("Invalid academic year or semester.")

    student = get_object_or_404(
        StudentProfile.objects.select_related(
            "user",
            "academic_record",
        ),
        pk=student_id,
        department=department,
        graduated=False,
        academic_record__isnull=False,
    )

    if (student.academic_record.current_semester + 1) // 2 != year:
        raise PermissionDenied("Student does not belong to this academic year.")

    if semester > student.academic_record.current_semester:
        raise PermissionDenied("This semester has not been reached yet.")

    # Get all active R23 subjects for this department and semester.
    subjects = Subject.objects.filter(
        department=department,
        regulation="R23",
        semester=semester,
        is_active=True,
    ).order_by("subject_code")

    subject_data = {}

    # Add every subject first, even if it has no attendance records.
    for subject in subjects:
        key = (subject.subject_code, subject.subject_name)

        subject_data[key] = {
            "subject_code": subject.subject_code,
            "subject_name": subject.subject_name,
            "total_classes": 0,
            "present_classes": 0,
            "absent_classes": 0,
        }

    # Fetch only PRESENT and ABSENT records.
    records = AttendanceRecord.objects.filter(
        student=student,
        session__calendar__semester=semester,
        status__in=["PRESENT", "ABSENT"],
    ).select_related(
        "session",
        "session__timetable",
        "session__timetable__subject",
    )

    for record in records:
        timetable = record.session.timetable
        subject = timetable.subject

        if timetable.timetable_type == "CLASS":
            subject_name = subject.subject_name
            subject_code = subject.subject_code
        else:
            subject_name = timetable.title or subject.subject_name
            subject_code = subject.subject_code

        key = (subject_code, subject_name)

        # Include an activity row if its title differs from the subject name.
        if key not in subject_data:
            subject_data[key] = {
                "subject_code": subject_code,
                "subject_name": subject_name,
                "total_classes": 0,
                "present_classes": 0,
                "absent_classes": 0,
            }

        subject_data[key]["total_classes"] += 1

        if record.status == "PRESENT":
            subject_data[key]["present_classes"] += 1
        elif record.status == "ABSENT":
            subject_data[key]["absent_classes"] += 1

    subject_summary = []

    for item in subject_data.values():
        total = item["total_classes"]
        present = item["present_classes"]

        item["percentage"] = round(
            (present / total) * 100, 2
        ) if total else 0

        subject_summary.append(item)

    subject_summary.sort(
        key=lambda item: (
            item["subject_code"],
            item["subject_name"],
        )
    )

    total_classes = sum(
        item["total_classes"] for item in subject_summary
    )

    present_classes = sum(
        item["present_classes"] for item in subject_summary
    )

    absent_classes = sum(
        item["absent_classes"] for item in subject_summary
    )

    semester_percentage = round(
        (present_classes / total_classes) * 100, 2
    ) if total_classes else 0

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Semester Summary",
    )

    context.update({
        "student": student,
        "department_name": department,
        "year_name": year_names[year],
        "semester": semester,
        "subject_summary": subject_summary,
        "total_classes": total_classes,
        "present_classes": present_classes,
        "absent_classes": absent_classes,
        "semester_percentage": semester_percentage,
        "back_url": reverse(
            "attendance:manage_attendance_semesters",
            kwargs={
                "department": department,
                "year": year,
                "student_id": student.pk,
            },
        ),
        "history_url": reverse(
            "attendance:manage_attendance_history",
            kwargs={
                "department": department,
                "year": year,
                "student_id": student.pk,
                "semester": semester,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_semester_detail.html",
        context,
    )




@login_required
@require_http_methods(["GET", "POST"])
def manage_attendance_history(
    request, department, year, student_id, semester
):
    check_admin_attendance_access(request)

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    if year not in year_names or semester < 1 or semester > 8:
        raise PermissionDenied("Invalid academic year or semester.")

    student = get_object_or_404(
        StudentProfile.objects.select_related(
            "user",
            "academic_record",
        ),
        pk=student_id,
        department=department,
        graduated=False,
        academic_record__isnull=False,
    )

    if (student.academic_record.current_semester + 1) // 2 != year:
        raise PermissionDenied("Student does not belong to this academic year.")

    if semester > student.academic_record.current_semester:
        raise PermissionDenied("This semester has not been reached yet.")

    date_from = (
        request.POST.get("date_from", "")
        if request.method == "POST"
        else request.GET.get("date_from", "")
    )
    date_to = (
        request.POST.get("date_to", "")
        if request.method == "POST"
        else request.GET.get("date_to", "")
    )

    try:
        parsed_date_from = date.fromisoformat(date_from) if date_from else None
        parsed_date_to = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        messages.error(request, "Please enter valid filter dates.")
        return redirect(request.path)

    if parsed_date_from and parsed_date_to:
        if parsed_date_from > parsed_date_to:
            messages.error(request, "From Date cannot be after To Date.")
            return redirect(request.path)

    records_queryset = AttendanceRecord.objects.filter(
        student=student,
        session__calendar__semester=semester,
    ).select_related(
        "session",
        "session__timetable",
        "session__timetable__subject",
    ).order_by(
        "session__session_date",
        "session__timetable__period",
        "id",
    )

    if parsed_date_from:
        records_queryset = records_queryset.filter(
            session__session_date__gte=parsed_date_from
        )

    if parsed_date_to:
        records_queryset = records_queryset.filter(
            session__session_date__lte=parsed_date_to
        )

    paginator = Paginator(records_queryset, 50)

    page_number = (
        request.POST.get("page", "1")
        if request.method == "POST"
        else request.GET.get("page", "1")
    )

    page_obj = paginator.get_page(page_number)

    if request.method == "POST":
        valid_statuses = {"PENDING", "PRESENT", "ABSENT"}
        submitted_statuses = {}

        for record in page_obj.object_list:
            field_name = f"status_{record.pk}"
            new_status = request.POST.get(field_name)

            if new_status not in valid_statuses:
                messages.error(
                    request,
                    f"Invalid attendance status for record {record.pk}.",
                )
                return redirect(request.get_full_path())

            submitted_statuses[record.pk] = new_status

        with transaction.atomic():
            for record in page_obj.object_list:
                new_status = submitted_statuses[record.pk]

                record.status = new_status
                record.source = "STAFF"
                record.marked_by = request.user
                record.marked_at = timezone.now()
                record.save()

        messages.success(
            request,
            "Attendance records updated successfully.",
        )

        query_string = request.GET.urlencode()

        if not query_string:
            query_string = (
                f"date_from={date_from}&date_to={date_to}&page={page_number}"
            )

        return redirect(f"{request.path}?{query_string}")

    context = get_admin_attendance_context(
        request,
        "Manage Attendance - Editable History",
    )

    context.update({
        "student": student,
        "department_name": department,
        "year_name": year_names[year],
        "semester": semester,
        "records": page_obj.object_list,
        "page_obj": page_obj,
        "date_from": date_from,
        "date_to": date_to,
        "back_url": reverse(
            "attendance:manage_attendance_semester_detail",
            kwargs={
                "department": department,
                "year": year,
                "student_id": student.pk,
                "semester": semester,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/manage_attendance_history.html",
        context,
    )



def get_admin_attendance_filter_context(request):
    department = request.GET.get("department", "").strip()
    academic_year = request.GET.get("academic_year", "").strip()
    semester = request.GET.get("semester", "").strip()
    attendance_date = request.GET.get("attendance_date", "").strip()
    status = request.GET.get("status", "").strip()
    search = request.GET.get("search", "").strip()

    departments = (
        Timetable.objects.order_by("department")
        .values_list("department", flat=True)
        .distinct()
    )

    academic_years = (
        SemesterCalendar.objects.order_by("-start_date")
        .values_list("academic_year", flat=True)
        .distinct()
    )

    return {
        "departments": departments,
        "academic_years": academic_years,
        "status_choices": AttendanceRecord.STATUS_CHOICES,
        "selected_department": department,
        "selected_academic_year": academic_year,
        "selected_semester": semester,
        "selected_date": attendance_date,
        "selected_status": status,
        "search": search,
    }


# ============================================================
# ADMIN ATTENDANCE RECORDS - PAGE 1
# DEPARTMENT SELECTION
# ============================================================


@login_required
@require_http_methods(["GET"])
def admin_attendance_records(request):

    check_admin_attendance_access(request)

    department_order = ["CSE", "ECE", "EEE", "CVL", "MEC", "CHE"]

    department_names = {
        "CSE": "Computer Science and Engineering",
        "ECE": "Electronics and Communication Engineering",
        "EEE": "Electrical and Electronics Engineering",
        "CVL": "Civil Engineering",
        "MEC": "Mechanical Engineering",
        "CHE": "Chemical Engineering",
    }

    department_counts = {
        item["department"]: item["student_count"]
        for item in StudentProfile.objects.filter(
            academic_record__isnull=False
        )
        .values("department")
        .annotate(student_count=Count("id"))
    }

    department_cards = []

    for department in department_order:
        if department in department_counts:
            department_cards.append({
                "name": department,
                "full_name": department_names[department],
                "student_count": department_counts[department],
                "url": reverse(
                    "attendance:admin_attendance_years",
                    kwargs={
                        "department": department,
                    },
                ),
            })

    context = get_admin_attendance_context(
        request,
        "Attendance Records - Departments",
    )

    context.update({
        "departments": department_cards,
    })

    return render(
        request,
        "admin/attendance/attendance_departments.html",
        context,
    )



# ============================================================
# PAGE 2 - YEAR SELECTION
# ============================================================

@login_required
@require_http_methods(["GET"])
def admin_attendance_years(request, department):

    check_admin_attendance_access(request)

    students = StudentProfile.objects.filter(
        department=department,
        academic_record__isnull=False,
    )

    if not students.exists():
        raise PermissionDenied("Invalid department.")

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    year_cards = []

    for year_number, year_name in year_names.items():

        first_semester = year_number * 2 - 1
        last_semester = year_number * 2

        student_count = students.filter(
            academic_record__current_semester__range=(
                first_semester,
                last_semester,
            )
        ).count()

        year_cards.append({
            "number": year_number,
            "label": year_name,
            "student_count": student_count,
            "url": reverse(
                "attendance:admin_attendance_students",
                kwargs={
                    "department": department,
                    "year": year_number,
                },
            ),
        })

    context = get_admin_attendance_context(
        request,
        f"{department} - Select Year",
    )

    context.update({
        "department": department,
        "department_name": department,
        "years": year_cards,
        "back_url": reverse(
            "attendance:admin_attendance_records"
        ),
    })

    return render(
        request,
        "admin/attendance/attendance_years.html",
        context,
    )


# ============================================================
# PAGE 3 - STUDENT LIST
# ============================================================

@login_required
@require_http_methods(["GET"])
def admin_attendance_students(request, department, year):

    check_admin_attendance_access(request)

    if year not in range(1, 5):
        raise PermissionDenied("Invalid academic year.")

    first_semester = year * 2 - 1
    last_semester = year * 2

    students = StudentProfile.objects.filter(
        department=department,
        academic_record__isnull=False,
        academic_record__current_semester__range=(
            first_semester,
            last_semester,
        ),
    ).select_related(
        "user",
        "academic_record",
    ).order_by("student_id")

    if not StudentProfile.objects.filter(
        department=department,
        academic_record__isnull=False,
    ).exists():
        raise PermissionDenied("Invalid department.")

    student_rows = []

    for student in students:

        student_rows.append({
            "student": student,
            "url": reverse(
                "attendance:admin_attendance_semesters",
                kwargs={
                    "department": department,
                    "year": year,
                    "student_id": student.pk,
                },
            ),
        })

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    context = get_admin_attendance_context(
        request,
        f"{department} - {year_names[year]} Students",
    )

    context.update({
        "department": department,
        "department_name": department,
        "year": year,
        "year_name": year_names[year],
        "students": student_rows,
        "back_url": reverse(
            "attendance:admin_attendance_years",
            kwargs={
                "department": department,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/attendance_students.html",
        context,
    )


# ============================================================
# PAGE 4 - SEMESTER SELECTION
# ============================================================

@login_required
@require_http_methods(["GET"])
def admin_attendance_semesters(
    request,
    department,
    year,
    student_id,
):

    check_admin_attendance_access(request)

    student = get_object_or_404(
        StudentProfile.objects.select_related(
            "user",
            "academic_record",
        ),
        pk=student_id,
        department=department,
        academic_record__isnull=False,
    )

    if year not in range(1, 5):
        raise PermissionDenied("Invalid academic year.")

    first_semester = year * 2 - 1
    last_semester = year * 2

    if not (
        first_semester
        <= student.academic_record.current_semester
        <= last_semester
    ):
        raise PermissionDenied("Invalid student year.")

    semesters = []

    for semester_number in range(
        1,
        student.academic_record.current_semester + 1,
    ):

        semesters.append({
            "number": semester_number,
            "url": reverse(
                "attendance:admin_attendance_semester_detail",
                kwargs={
                    "department": department,
                    "year": year,
                    "student_id": student.pk,
                    "semester": semester_number,
                },
            ),
        })

    year_names = {
        1: "First Year",
        2: "Second Year",
        3: "Third Year",
        4: "Fourth Year",
    }

    context = get_admin_attendance_context(
        request,
        f"{student.student_id} - Select Semester",
    )

    context.update({
        "student": student,
        "department": department,
        "department_name": department,
        "year": year,
        "year_name": year_names[year],
        "semesters": semesters,
        "back_url": reverse(
            "attendance:admin_attendance_students",
            kwargs={
                "department": department,
                "year": year,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/attendance_semesters.html",
        context,
    )


# ============================================================
# PAGE 5 - SEMESTER ATTENDANCE SUMMARY
# ============================================================

@login_required
@require_http_methods(["GET"])
def admin_attendance_semester_detail(
    request,
    department,
    year,
    student_id,
    semester,
):

    check_admin_attendance_access(request)

    student = get_object_or_404(
        StudentProfile.objects.select_related(
            "user",
            "academic_record",
        ),
        pk=student_id,
        department=department,
        academic_record__isnull=False,
    )

    if semester < 1 or semester > student.academic_record.current_semester:
        raise PermissionDenied("Invalid semester.")

    academic_year, _, _ = get_semester_calendar_dates(
        student.admission_year,
        semester,
    )

    records = AttendanceRecord.objects.filter(
        student=student,
        session__calendar__semester=semester,
        session__calendar__academic_year=academic_year,
        status__in=["PRESENT", "ABSENT"],
    ).select_related(
        "session__timetable__subject",
    )

    subject_summary = records.values(
        "session__timetable__timetable_type",
        "session__timetable__title",
        "session__timetable__subject__subject_code",
        "session__timetable__subject__subject_name",
    ).annotate(
        total_classes=Count("id"),
        present_classes=Count(
            "id",
            filter=Q(status="PRESENT"),
        ),
        absent_classes=Count(
            "id",
            filter=Q(status="ABSENT"),
        ),
    ).order_by(
        "session__timetable__timetable_type",
        "session__timetable__subject__subject_name",
        "session__timetable__title",
    )

    for item in subject_summary:

        timetable_type = item[
            "session__timetable__timetable_type"
        ]

        subject_name = item[
            "session__timetable__subject__subject_name"
        ]

        timetable_title = item[
            "session__timetable__title"
        ]

        if timetable_type in ["PROJECT", "INTERNSHIP"]:
            item["subject"] = (
                timetable_title
                or subject_name
                or timetable_type.title()
            )
        else:
            item["subject"] = subject_name or "Regular Class"

        item["percentage"] = (
            item["present_classes"] / item["total_classes"] * 100
            if item["total_classes"]
            else 0
        )

    totals = records.aggregate(
        total=Count("id"),
        present=Count(
            "id",
            filter=Q(status="PRESENT"),
        ),
        absent=Count(
            "id",
            filter=Q(status="ABSENT"),
        ),
    )

    total_classes = totals["total"] or 0
    present_classes = totals["present"] or 0
    absent_classes = totals["absent"] or 0

    semester_total = {
        "total_classes": total_classes,
        "present_classes": present_classes,
        "absent_classes": absent_classes,
        "percentage": (
            round(present_classes / total_classes * 100, 2)
            if total_classes
            else 0
        ),
    }

    history_url = reverse(
        "attendance:admin_attendance_history",
        kwargs={
            "department": department,
            "year": year,
            "student_id": student.pk,
            "semester": semester,
        },
    )

    context = get_admin_attendance_context(
        request,
        f"{student.student_id} - Semester {semester}",
    )

    context.update({
        "student": student,
        "semester": semester,
        "department_name": department,
        "year_name": f"{year} Year",
        "subject_summary": subject_summary,
        "semester_total": semester_total,
        "history_url": history_url,
        "back_url": reverse(
            "attendance:admin_attendance_semesters",
            kwargs={
                "department": department,
                "year": year,
                "student_id": student.pk,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/attendance_semester_detail.html",
        context,
    )


# ============================================================
# PAGE 6 - DETAILED ATTENDANCE HISTORY
# ============================================================

@login_required
@require_http_methods(["GET"])
def admin_attendance_history(
    request,
    department,
    year,
    student_id,
    semester,
):

    check_admin_attendance_access(request)

    student = get_object_or_404(
        StudentProfile.objects.select_related(
            "user",
            "academic_record",
        ),
        pk=student_id,
        department=department,
        academic_record__isnull=False,
    )

    if semester < 1 or semester > student.academic_record.current_semester:
        raise PermissionDenied("Invalid semester.")

    academic_year, _, _ = get_semester_calendar_dates(
        student.admission_year,
        semester,
    )

    records = AttendanceRecord.objects.filter(
        student=student,
        session__calendar__semester=semester,
        session__calendar__academic_year=academic_year,
        status__in=["PRESENT", "ABSENT"],
    ).select_related(
        "session__timetable__subject",
        "session__calendar",
    ).order_by(
        "session__session_date",
        "session__timetable__period",
    )

    from_date_value = request.GET.get("date_from", "")
    to_date_value = request.GET.get("date_to", "")

    from_date = None
    to_date = None
    date_filter_error = False

    if from_date_value:
        try:
            from_date = date.fromisoformat(from_date_value)
        except (ValueError, TypeError):
            date_filter_error = True

    if to_date_value:
        try:
            to_date = date.fromisoformat(to_date_value)
        except (ValueError, TypeError):
            date_filter_error = True

    if from_date and to_date and from_date > to_date:
        date_filter_error = True
        from_date = None
        to_date = None

    if from_date:
        records = records.filter(
            session__session_date__gte=from_date
        )

    if to_date:
        records = records.filter(
            session__session_date__lte=to_date
        )

    records = Paginator(records, 50).get_page(
        request.GET.get("page")
    )

    context = get_admin_attendance_context(
        request,
        f"{student.student_id} - Semester {semester} History",
    )

    context.update({
        "student": student,
        "semester": semester,
        "department_name": department,
        "year_name": f"{year} Year",
        "attendance_records": records,
        "date_from": from_date_value,
        "date_to": to_date_value,
        "date_filter_error": date_filter_error,
        "back_url": reverse(
            "attendance:admin_attendance_semester_detail",
            kwargs={
                "department": department,
                "year": year,
                "student_id": student.pk,
                "semester": semester,
            },
        ),
    })

    return render(
        request,
        "admin/attendance/attendance_history.html",
        context,
    )


# ============================================================
# ADMIN MANAGE ATTENDANCE
# EXISTING ADD / EDIT / DELETE FUNCTIONALITY
# ============================================================

@login_required
@require_http_methods(["GET", "POST"])
def admin_attendance(request):

    _, is_admin = get_attendance_access(request)

    if not is_admin:
        raise PermissionDenied(
            "Only administrators can manage historical attendance."
        )

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "delete":
            record = get_object_or_404(
                AttendanceRecord,
                pk=request.POST.get("record_id"),
            )

            record.delete()

            messages.success(
                request,
                "Attendance record deleted successfully.",
            )

            return redirect("attendance:admin_attendance")

        if action == "edit":
            try:
                record = get_object_or_404(
                    AttendanceRecord,
                    pk=request.POST.get("record_id"),
                )

                status = request.POST.get("status")

                valid_statuses = {
                    choice[0]
                    for choice in AttendanceRecord.STATUS_CHOICES
                }

                if status not in valid_statuses:
                    raise ValueError("Invalid attendance status.")

                with transaction.atomic():
                    record.status = status
                    record.source = "STAFF"
                    record.marked_by = request.user
                    record.marked_at = timezone.now()
                    record.save()

                messages.success(
                    request,
                    "Attendance record updated successfully.",
                )

            except (ValueError, ValidationError) as error:
                messages.error(request, str(error))

            except Exception as error:
                messages.error(
                    request,
                    f"Could not update attendance: {error}",
                )

            return redirect("attendance:admin_attendance")

        if action == "add":
            try:
                calendar = get_object_or_404(
                    SemesterCalendar,
                    pk=request.POST.get("calendar_id"),
                )

                timetable = get_object_or_404(
                    Timetable.objects.select_related("subject"),
                    pk=request.POST.get("timetable_id"),
                )

                student = get_object_or_404(
                    StudentProfile.objects.select_related(
                        "user",
                        "academic_record",
                    ),
                    pk=request.POST.get("student_id"),
                )

                session_date = date.fromisoformat(
                    request.POST.get("session_date", "")
                )

                status = request.POST.get("status")

                valid_statuses = {
                    choice[0]
                    for choice in AttendanceRecord.STATUS_CHOICES
                }

                if status not in valid_statuses:
                    raise ValueError("Invalid attendance status.")

                if timetable.semester != calendar.semester:
                    raise ValueError(
                        "Timetable semester and calendar semester "
                        "do not match."
                    )

                with transaction.atomic():
                    session, created = (
                        AttendanceSession.objects.get_or_create(
                            timetable=timetable,
                            session_date=session_date,
                            defaults={
                                "calendar": calendar,
                                "status": "SCHEDULED",
                            },
                        )
                    )

                    if session.calendar_id != calendar.pk:
                        raise ValueError(
                            "This session already belongs to another "
                            "semester calendar."
                        )

                    if session.status == "CANCELLED":
                        raise ValueError(
                            "Cannot add attendance to a cancelled session."
                        )

                    AttendanceRecord.objects.create(
                        session=session,
                        student=student,
                        status=status,
                        source="STAFF",
                        marked_by=request.user,
                        marked_at=timezone.now(),
                    )

                messages.success(
                    request,
                    "Attendance record added successfully.",
                )

            except (ValueError, ValidationError) as error:
                messages.error(request, str(error))

            except Exception as error:
                messages.error(
                    request,
                    f"Could not add attendance: {error}",
                )

            return redirect("attendance:admin_attendance")

    records = get_admin_attendance_records(request)

    records = Paginator(records, 50).get_page(
        request.GET.get("page")
    )

    calendars = SemesterCalendar.objects.all().order_by(
        "-start_date",
        "semester",
    )

    timetables = Timetable.objects.filter(
        timetable_type__in=["CLASS", "PROJECT", "INTERNSHIP"]
    ).select_related("subject").order_by(
        "department",
        "semester",
        "day",
        "period",
    )

    students = StudentProfile.objects.filter(
        graduated=False,
        academic_record__isnull=False,
    ).select_related(
        "user",
        "academic_record",
    ).order_by("department", "student_id")

    context = {
        **admin.site.each_context(request),
        "title": "Manage Attendance",
        "records": records,
        "calendars": calendars,
        "timetables": timetables,
        "students": students,
        **get_admin_attendance_filter_context(request),
    }

    return render(
        request,
        "admin/attendance/admin_attendance.html",
        context,
    )

def admin_attendance_dashboard(request):
    check_admin_attendance_access(request)

    context = get_admin_attendance_context(request, "Attendance")

    return render(
        request,
        "admin/attendance/dashboard.html",
        context
    )
