from decimal import Decimal, InvalidOperation
from types import SimpleNamespace
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Count
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse

from accounts.models import StudentProfile, StaffProfile

from .models import (
    Subject,
    StudentAcademicRecord,
    StudentMark,
    Timetable,
)


# --------------------------------------------------
# COURSE DETAILS
# --------------------------------------------------


# --------------------------------------------------
# COURSE DETAILS - PAGE 1: SEMESTER SELECTION
# --------------------------------------------------

@login_required
def course_details(request):
    user = request.user
    is_superuser = user.is_superuser
    is_staff_user = user.is_staff or is_superuser

    base_subjects = Subject.objects.filter(
        regulation="R23",
        is_active=True
    )

    selected_department = ""

    if is_staff_user:
        departments = list(
            base_subjects
            .values_list("department", flat=True)
            .distinct()
            .order_by("department")
        )

        selected_department = request.GET.get(
            "department", ""
        )

        if selected_department not in departments:
            selected_department = ""

        department_subject_counts = list(
            base_subjects
            .values("department")
            .annotate(total_subjects=Count("id"))
            .order_by("department")
        )

        department_subject_count = 0

        if selected_department:
            department_subject_count = base_subjects.filter(
                department=selected_department
            ).count()

    else:
        try:
            profile = user.student_profile

            selected_department = profile.department

        except AttributeError:
            return render(
                request,
                "academics/course_details/course_details.html",
                {
                    "error": "Your student profile is not available."
                }
            )

        departments = [selected_department]

        department_subject_count = base_subjects.filter(
            department=selected_department
        ).count()

        department_subject_counts = []

    context = {
        "departments": departments,
        "selected_department": selected_department,
        "is_superuser": is_superuser,
        "is_staff_user": is_staff_user,
        "department_subject_counts": department_subject_counts,
        "department_subject_count": department_subject_count,
    }

    return render(
        request,
        "academics/course_details/course_details.html",
        context
    )


# --------------------------------------------------
# COURSE DETAILS - PAGE 2: SUBJECT DETAILS
# --------------------------------------------------

@login_required
def course_semester_details(request, semester):
    user = request.user
    is_superuser = user.is_superuser
    is_staff_user = user.is_staff or is_superuser

    base_subjects = Subject.objects.filter(
        regulation="R23",
        is_active=True
    )

    # ----------------------------------------------
    # DEPARTMENT ACCESS
    # ----------------------------------------------

    if is_staff_user:

        departments = list(
            base_subjects
            .values_list("department", flat=True)
            .distinct()
            .order_by("department")
        )

        selected_department = request.GET.get(
            "department", ""
        )

        if selected_department not in departments:
            messages.error(
                request,
                "Please select a valid department."
            )
            return redirect("academics:course_details")

    else:
        try:
            profile = user.student_profile
            selected_department = profile.department

        except AttributeError:
            messages.error(
                request,
                "Your student profile is not available."
            )
            return redirect("dashboard")

    # ----------------------------------------------
    # VALIDATE SEMESTER
    # ----------------------------------------------

    if semester == "all":
        selected_semester = "all"
        subjects = base_subjects.filter(
            department=selected_department
        ).order_by(
            "semester",
            "subject_code"
        )

        page_heading = "All Semester Details"

    else:
        try:
            semester_number = int(semester)

        except (TypeError, ValueError):
            messages.error(
                request,
                "Invalid semester selected."
            )
            return redirect(
                "academics:course_details"
            )

        if semester_number not in range(1, 9):
            messages.error(
                request,
                "Please select a valid semester."
            )
            return redirect(
                "academics:course_details"
            )

        selected_semester = semester_number

        subjects = base_subjects.filter(
            department=selected_department,
            semester=semester_number
        ).order_by(
            "subject_code"
        )

        page_heading = f"Semester {semester_number} Details"

    # ----------------------------------------------
    # SUBJECT COUNTS
    # ----------------------------------------------

    total_subjects = subjects.count()

    context = {
        "subjects": subjects,
        "selected_department": selected_department,
        "selected_semester": selected_semester,
        "page_heading": page_heading,
        "total_subjects": total_subjects,
        "is_superuser": is_superuser,
        "is_staff_user": is_staff_user,
    }

    return render(
        request,
        "academics/course_details/semester_details.html",
        context
    )


# --------------------------------------------------
# STAFF SUBJECTS
# --------------------------------------------------

@login_required
def staff_subjects(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    if not staff_profile and not is_admin:
        messages.error(
            request,
            "You are not authorized to view this page."
        )
        return redirect("dashboard")

    base_subjects = Subject.objects.filter(
        regulation="R23",
        is_active=True
    )

    departments = []

    if is_admin:
        departments = list(
            base_subjects.values_list(
                "department",
                flat=True
            ).distinct().order_by("department")
        )

        selected_department = request.GET.get("department", "")

        if selected_department not in departments:
            selected_department = ""
    else:
        selected_department = staff_profile.department

    step = request.GET.get("step", "year")

    years = [
        {"number": 1, "label": "1st Year"},
        {"number": 2, "label": "2nd Year"},
        {"number": 3, "label": "3rd Year"},
        {"number": 4, "label": "4th Year"},
    ]

    if step not in ("year", "semester", "subjects"):
        return redirect("academics:staff_subjects")

    if step == "year":
        return render(
            request,
            "academics/staff_subjects/year.html",
            {
                "departments": departments,
                "selected_department": selected_department,
                "is_admin": is_admin,
                "years": years,
            }
        )

    if not selected_department:
        return redirect("academics:staff_subjects")

    year_semesters = {
        1: [1, 2],
        2: [3, 4],
        3: [5, 6],
        4: [7, 8],
    }

    try:
        year_number = int(request.GET.get("year", ""))
    except (TypeError, ValueError):
        return redirect(
            f"{reverse('academics:staff_subjects')}?"
            f"department={selected_department}"
        )

    if year_number not in year_semesters:
        return redirect(
            f"{reverse('academics:staff_subjects')}?"
            f"department={selected_department}"
        )

    if step == "semester":
        return render(
            request,
            "academics/staff_subjects/semester.html",
            {
                "selected_department": selected_department,
                "selected_year": year_number,
                "semesters": year_semesters[year_number],
                "is_admin": is_admin,
            }
        )

    try:
        semester_number = int(request.GET.get("semester", ""))
    except (TypeError, ValueError):
        return redirect(
            f"{reverse('academics:staff_subjects')}?"
            f"step=semester&year={year_number}"
            f"&department={selected_department}"
        )

    if semester_number not in year_semesters[year_number]:
        return redirect(
            f"{reverse('academics:staff_subjects')}?"
            f"step=semester&year={year_number}"
            f"&department={selected_department}"
        )

    subjects = base_subjects.filter(
        department=selected_department,
        semester=semester_number
    ).order_by("subject_code")

    return render(
        request,
        "academics/staff_subjects/subjects_list.html",
        {
            "subjects": subjects,
            "selected_department": selected_department,
            "selected_year": year_number,
            "selected_semester": semester_number,
            "is_admin": is_admin,
        }
    )


# --------------------------------------------------
# STAFF MARKS
# --------------------------------------------------


@login_required
def staff_marks(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    if not is_admin and not staff_profile:
        messages.error(
            request,
            "You are not authorized to manage student marks."
        )
        return redirect("dashboard")

    # --------------------------------------------------
    # PAGE 1: SELECT ACADEMIC YEAR
    # --------------------------------------------------
    year_options = [
        {"number": 1, "label": "1st Year"},
        {"number": 2, "label": "2nd Year"},
        {"number": 3, "label": "3rd Year"},
        {"number": 4, "label": "4th Year"},
    ]

    selected_year_value = request.GET.get(
        "year",
        request.POST.get("year", "")
    )

    if not selected_year_value:
        return render(
            request,
            "academics/staff_marks/staff_marks_year.html",
            {
                "year_options": year_options,
                "is_admin": is_admin,
            }
        )

    try:
        selected_year = int(selected_year_value)
    except (TypeError, ValueError):
        selected_year = None

    if selected_year not in (1, 2, 3, 4):
        messages.error(request, "Please select a valid academic year.")
        return redirect("academics:staff_marks")

    # --------------------------------------------------
    # DEPARTMENT ACCESS
    # --------------------------------------------------
    all_departments = list(
        Subject.objects.filter(
            regulation="R23",
            is_active=True
        )
        .values_list("department", flat=True)
        .distinct()
        .order_by("department")
    )

    if is_admin:
        departments = all_departments
    else:
        departments = [staff_profile.department]

    selected_department = request.GET.get(
        "department",
        request.POST.get("department", "")
    )

    if not is_admin:
        selected_department = staff_profile.department

    if selected_department not in departments:
        selected_department = ""

    # --------------------------------------------------
    # PAGE 2: SELECT STUDENT
    # --------------------------------------------------
    semester_ranges = {
        1: (1, 2),
        2: (3, 4),
        3: (5, 6),
        4: (7, 8),
    }

    first_semester, last_semester = semester_ranges[selected_year]

    students = StudentProfile.objects.none()

    if selected_department:
        students = (
            StudentProfile.objects.filter(
                department=selected_department,
                graduated=False,
                academic_record__current_semester__range=(
                    first_semester,
                    last_semester
                )
            )
            .select_related("user", "academic_record")
            .order_by("student_id")
        )

    selected_student_id = request.GET.get(
        "student_id",
        request.POST.get("student_id", "")
    )

    selected_student = (
        students.filter(student_id=selected_student_id).first()
        if selected_student_id
        else None
    )

    # If no student is selected, display the student-selection page.
    if not selected_student:
        if selected_student_id:
            messages.error(
                request,
                "The selected student does not belong to this year "
                "or department."
            )

        return render(
            request,
            "academics/staff_marks/staff_marks_students.html",
            {
                "year_options": year_options,
                "selected_year": selected_year,
                "selected_year_label": dict(
                    (item["number"], item["label"])
                    for item in year_options
                )[selected_year],
                "departments": departments,
                "selected_department": selected_department,
                "students": students,
                "is_admin": is_admin,
            }
        )

    # --------------------------------------------------
    # PAGE 3: STUDENT SEMESTERS AND MARKS
    # --------------------------------------------------
    academic_record = StudentAcademicRecord.objects.filter(
        student=selected_student
    ).first()

    if not academic_record:
        messages.error(
            request,
            "Academic record not found for this student."
        )
        return redirect(
            f"{reverse('academics:staff_marks')}?"
            f"{urlencode({
                'year': selected_year,
                'department': selected_department
            })}"
        )

    current_semester = academic_record.current_semester

    selected_semester_value = request.GET.get(
        "semester",
        request.POST.get("semester", str(current_semester))
    )

    try:
        semester_number = int(selected_semester_value)
    except (TypeError, ValueError):
        semester_number = current_semester

    if not 1 <= semester_number <= current_semester:
        semester_number = current_semester

    semesters = range(1, current_semester + 1)

    subjects = Subject.objects.filter(
        department=selected_student.department,
        regulation="R23",
        is_active=True,
        semester=semester_number
    ).order_by("subject_code")

    marks = (
        StudentMark.objects.filter(
            student=selected_student,
            semester=semester_number
        )
        .select_related("subject")
        .order_by("subject__subject_code")
    )

    marks_by_subject = {
        mark.subject_id: mark
        for mark in marks
    }

    subject_rows = [
        {
            "subject": subject,
            "mark": marks_by_subject.get(subject.id)
        }
        for subject in subjects
    ]

    semester_marks_complete = (
        bool(subject_rows)
        and all(
            item["mark"] is not None
            and item["mark"].internal_test_1 is not None
            and item["mark"].internal_test_2 is not None
            and item["mark"].assignments is not None
            and item["mark"].semester_exam_marks is not None
            for item in subject_rows
        )
    )

    # Editing is allowed only in the current semester.
    selected_mark = None
    edit_id = request.GET.get("edit")

    if edit_id and semester_number == current_semester:
        selected_mark = marks.filter(pk=edit_id).first()

    semester_summary = academic_record.get_semester_summary(
        semester_number
    )

    cumulative_summary = academic_record.get_cgpa_through(
        semester_number
    )

    # --------------------------------------------------
    # SAVE OR UPDATE MARKS
    # --------------------------------------------------
    if request.method == "POST":
        posted_department = request.POST.get("department", "")
        posted_student_id = request.POST.get("student_id", "")
        posted_semester = request.POST.get("semester", "")

        try:
            if not is_admin:
                posted_department = staff_profile.department

            if posted_department not in departments:
                raise ValidationError(
                    "You are not authorized to access this department."
                )

            student = get_object_or_404(
                StudentProfile,
                student_id=posted_student_id,
                department=posted_department,
                graduated=False
            )

            student_record = get_object_or_404(
                StudentAcademicRecord,
                student=student
            )

            semester = int(posted_semester)

            if not 1 <= semester <= student_record.current_semester:
                raise ValidationError(
                    "You can only access semesters up to the "
                    "student's current semester."
                )

            # Previous semesters are strictly read-only.
            if semester != student_record.current_semester:
                raise ValidationError(
                    "Marks can only be added or edited "
                    "in the student's current semester."
                )

            action = request.POST.get("action", "save")

            if action == "delete":
                raise ValidationError(
                    "Deleting student marks is not allowed here."
                )

            mark_id = request.POST.get("mark_id")

            if mark_id:
                mark = get_object_or_404(
                    StudentMark,
                    pk=mark_id,
                    student=student,
                    semester=semester
                )
                subject = mark.subject

            else:
                subject = get_object_or_404(
                    Subject,
                    pk=request.POST.get("subject"),
                    department=student.department,
                    semester=semester,
                    regulation="R23",
                    is_active=True
                )

                mark = StudentMark(
                    student=student,
                    subject=subject,
                    semester=semester
                )

            def get_mark_value(field_name):
                value = request.POST.get(field_name, "").strip()

                if not value:
                    return None

                try:
                    return Decimal(value)
                except InvalidOperation:
                    raise ValidationError(
                        f"Enter a valid number for "
                        f"{field_name.replace('_', ' ')}."
                    )

            mark.internal_test_1 = get_mark_value("internal_test_1")
            mark.internal_test_2 = get_mark_value("internal_test_2")
            mark.assignments = get_mark_value("assignments")
            mark.semester_exam_marks = get_mark_value(
                "semester_exam_marks"
            )
            mark.mark_source = "STAFF"

            mark.full_clean()
            mark.save()

            messages.success(
                request,
                "Student marks updated successfully."
                if mark_id
                else "Student marks saved successfully."
            )

        except (
            StudentProfile.DoesNotExist,
            StudentAcademicRecord.DoesNotExist,
            Subject.DoesNotExist,
        ):
            messages.error(
                request,
                "Invalid student, academic record or subject."
            )

        except (ValidationError, IntegrityError) as error:
            if isinstance(error, ValidationError):
                error_messages = error.messages
            else:
                error_messages = [
                    "Marks already exist for this student and subject."
                ]

            for error_message in error_messages:
                messages.error(request, error_message)

        return redirect(
            f"{reverse('academics:staff_marks')}?"
            f"{urlencode({
                'year': selected_year,
                'department': posted_department,
                'student_id': posted_student_id,
                'semester': posted_semester
            })}"
        )

    # --------------------------------------------------
    # PAGE 3 CONTEXT
    # --------------------------------------------------
    context = {
        "year_options": year_options,
        "selected_year": selected_year,
        "selected_department": selected_department,
        "departments": departments,
        "selected_student": selected_student,
        "selected_student_id": selected_student_id,
        "academic_record": academic_record,
        "current_semester": current_semester,
        "selected_semester": semester_number,
        "semesters": semesters,
        "subjects": subject_rows,
        "marks": marks,
        "selected_mark": selected_mark,
        "semester_summary": semester_summary,
        "cumulative_summary": cumulative_summary,
        "is_admin": is_admin,
        "semester_marks_complete": semester_marks_complete,
        "can_edit_marks": semester_number == current_semester,
    }

    return render(
        request,
        "academics/staff_marks/staff_marks_semesters.html",
        context
    )



# --------------------------------------------------
# STUDENT MARKS
# --------------------------------------------------

@login_required
def student_marks(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect("academics:staff_marks")

    try:
        profile = request.user.student_profile

        academic_record = StudentAcademicRecord.objects.get(
            student=profile
        )

    except (
        AttributeError,
        StudentAcademicRecord.DoesNotExist
    ):
        messages.error(
            request,
            "Your academic record is not available."
        )
        return redirect("dashboard")

    current_semester = academic_record.current_semester

    # Always show marks up to the student's current semester.
    visible_semester_limit = max(
        0,
        min(current_semester, 8)
    )

    existing_marks = {
        (mark.semester, mark.subject_id): mark
        for mark in StudentMark.objects.filter(
            student=profile,
            semester__gte=1,
            semester__lte=visible_semester_limit
        ).select_related("subject")
    }

    semester_summaries = []
    all_student_marks = []

    for semester_number in range(
        1,
        visible_semester_limit + 1
    ):

        semester_subjects = Subject.objects.filter(
            department=profile.department,
            regulation="R23",
            is_active=True,
            semester=semester_number
        ).order_by("subject_code")

        semester_marks = []

        for subject in semester_subjects:

            mark = existing_marks.get(
                (semester_number, subject.id)
            )

            if mark is None:
                mark = SimpleNamespace(
                    subject=subject,
                    internal_test_1=None,
                    internal_test_2=None,
                    assignments=None,
                    semester_exam_marks=None,
                    internal_total=None,
                    grand_total=None,
                    grade=None,
                    grade_point=None,
                    result_status=None,
                    mark_source="",
                )

            semester_marks.append(mark)
            all_student_marks.append(mark)

        summary = academic_record.get_semester_summary(
            semester_number
        )

        cumulative_summary = (
            academic_record.get_cgpa_through(
                semester_number
            )
        )

        semester_summaries.append({
            "semester": semester_number,
            "marks": semester_marks,
            "summary": summary,
            "cumulative": cumulative_summary,
        })

    context = {
        "profile": profile,
        "current_semester": current_semester,
        "visible_semester_limit": visible_semester_limit,
        "marks": all_student_marks,
        "semester_summaries": semester_summaries,
    }

    return render(
        request,
        "academics/student_marks/student_marks.html",
        context
    )


# --------------------------------------------------
# STUDENT TIMETABLE
# --------------------------------------------------

@login_required
def student_timetable(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect("admin:academics_timetable_changelist")

    try:
        profile = request.user.student_profile
        academic_record = StudentAcademicRecord.objects.get(
            student=profile
        )
    except (
        AttributeError,
        StudentAcademicRecord.DoesNotExist,
    ):
        messages.error(
            request,
            "Your academic record is not available."
        )
        return redirect("dashboard")

    current_semester = academic_record.current_semester

    timetable_items = Timetable.objects.filter(
        department=profile.department,
        semester=current_semester,
    ).select_related(
        "subject"
    ).order_by(
        "day",
        "period",
        "start_time",
        "subject__subject_code",
    )

    day_names = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]

    # Regular class timetable
    class_entries = timetable_items.filter(
        timetable_type="CLASS"
    )

    timetable = {
        day: {
            period: None
            for period in range(1, 7)
        }
        for day in range(6)
    }

    for entry in class_entries:
        timetable[entry.day][entry.period] = entry.subject

    days = [
        {
            "number": day,
            "name": day_names[day],
            "periods": [
                timetable[day][period]
                for period in range(1, 7)
            ],
        }
        for day in range(6)
    ]

    # Project, internship and other activities
    activities = timetable_items.exclude(
        timetable_type="CLASS"
    )

    activity_days = [
        {
            "number": day,
            "name": day_names[day],
            "activities": activities.filter(day=day),
        }
        for day in range(6)
    ]

    has_timetable = class_entries.exists()
    has_activities = activities.exists()

    context = {
        "profile": profile,
        "department": profile.department,
        "current_semester": current_semester,
        "days": days,
        "activities": activities,
        "activity_days": activity_days,
        "has_timetable": has_timetable,
        "has_activities": has_activities,
        "show_normal_timetable": current_semester <= 7,
        "is_activity_only": current_semester == 8,
    }

    return render(
        request,
        "academics/student_timetable/student_timetable.html",
        context
    )


# --------------------------------------------------
# STAFF TIMETABLE
# --------------------------------------------------

@login_required
def staff_timetable(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    if not staff_profile and not is_admin:
        messages.error(
            request,
            "You are not authorized to view this page."
        )
        return redirect("dashboard")

    # ----------------------------------------------
    # DEPARTMENT SELECTION
    # ----------------------------------------------

    if is_admin:
        departments = list(
            Timetable.objects.values_list(
                "department",
                flat=True
            ).distinct().order_by("department")
        )

        selected_department = request.GET.get(
            "department",
            ""
        )

        if selected_department not in departments:
            selected_department = ""

    else:
        departments = [staff_profile.department]
        selected_department = staff_profile.department

    # ----------------------------------------------
    # YEAR OPTIONS
    # ----------------------------------------------

    years = [
        {"number": 1, "label": "1st Year"},
        {"number": 2, "label": "2nd Year"},
        {"number": 3, "label": "3rd Year"},
        {"number": 4, "label": "4th Year"},
    ]

    year_semesters = {
        1: [1, 2],
        2: [3, 4],
        3: [5, 6],
        4: [7, 8],
    }

    step = request.GET.get("step", "year")

    if step not in ("year", "semester", "timetable"):
        return redirect("academics:staff_timetable")

    # ----------------------------------------------
    # PAGE 1: YEAR SELECTION
    # ----------------------------------------------

    if step == "year":
        return render(
            request,
            "academics/staff_timetable/year.html",
            {
                "departments": departments,
                "selected_department": selected_department,
                "is_admin": is_admin,
                "years": years,
            }
        )

    # Department must be selected before proceeding.
    if not selected_department:
        return redirect("academics:staff_timetable")

    # ----------------------------------------------
    # VALIDATE SELECTED YEAR
    # ----------------------------------------------

    try:
        year_number = int(
            request.GET.get("year", "")
        )
    except (TypeError, ValueError):
        return redirect(
            f"{reverse('academics:staff_timetable')}?"
            f"department={selected_department}"
        )

    if year_number not in year_semesters:
        return redirect(
            f"{reverse('academics:staff_timetable')}?"
            f"department={selected_department}"
        )

    # ----------------------------------------------
    # PAGE 2: SEMESTER SELECTION
    # ----------------------------------------------

    if step == "semester":
        return render(
            request,
            "academics/staff_timetable/semester.html",
            {
                "selected_department": selected_department,
                "selected_year": year_number,
                "semesters": year_semesters[year_number],
                "is_admin": is_admin,
            }
        )

    # ----------------------------------------------
    # VALIDATE SELECTED SEMESTER
    # ----------------------------------------------

    try:
        semester_number = int(
            request.GET.get("semester", "")
        )
    except (TypeError, ValueError):
        return redirect(
            f"{reverse('academics:staff_timetable')}?"
            f"step=semester&year={year_number}"
            f"&department={selected_department}"
        )

    if semester_number not in year_semesters[year_number]:
        return redirect(
            f"{reverse('academics:staff_timetable')}?"
            f"step=semester&year={year_number}"
            f"&department={selected_department}"
        )

    # ----------------------------------------------
    # PAGE 3: SELECTED SEMESTER TIMETABLE
    # ----------------------------------------------

    semester_items = Timetable.objects.filter(
        department=selected_department,
        semester=semester_number
    ).select_related(
        "subject"
    ).order_by(
        "day",
        "period",
        "start_time"
    )

    class_entries = semester_items.filter(
        timetable_type="CLASS"
    )

    activities = semester_items.exclude(
        timetable_type="CLASS"
    )

    day_names = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]

    timetable_grid = {
        day: {
            period: None
            for period in range(1, 7)
        }
        for day in range(6)
    }

    for entry in class_entries:
        if entry.period:
            timetable_grid[entry.day][entry.period] = entry.subject

    days = [
        {
            "name": day_names[day],
            "periods": [
                timetable_grid[day][period]
                for period in range(1, 7)
            ],
        }
        for day in range(6)
    ]

    activity_days = [
        {
            "name": day_names[day],
            "activities": activities.filter(
                day=day
            ),
        }
        for day in range(6)
    ]

    schedule = {
        "semester": semester_number,
        "days": days,
        "activity_days": activity_days,
        "has_timetable": class_entries.exists(),
        "has_activities": activities.exists(),
    }

    return render(
        request,
        "academics/staff_timetable/timetable.html",
        {
            "schedule": schedule,
            "selected_department": selected_department,
            "selected_year": year_number,
            "selected_semester": semester_number,
            "is_admin": is_admin,
        }
    )