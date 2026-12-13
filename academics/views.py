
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

from accounts.models import StudentProfile

from .models import (
    Subject,
    StudentAcademicRecord,
    StudentMark,
    Timetable,
)


# --------------------------------------------------
# COURSE DETAILS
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
    current_semester = 8
    semester_limit = 8

    if is_staff_user:
        departments = list(
            base_subjects
            .values_list("department", flat=True)
            .distinct()
            .order_by("department")
        )

        selected_department = request.GET.get("department", "")

        if selected_department not in departments:
            selected_department = ""

        department_subject_counts = list(
            base_subjects
            .values("department")
            .annotate(total_subjects=Count("id"))
            .order_by("department")
        )

    else:
        try:
            profile = user.student_profile
            selected_department = profile.department

            academic_record = StudentAcademicRecord.objects.get(
                student=profile
            )

            current_semester = academic_record.current_semester

        except (
            AttributeError,
            StudentAcademicRecord.DoesNotExist
        ):
            return render(
                request,
                "academics/course_details.html",
                {
                    "error": "Your academic record is not available."
                }
            )

        # Students can access only their own department.
        departments = [selected_department]

        department_subject_counts = list(
            base_subjects
            .filter(department=selected_department)
            .values("department")
            .annotate(total_subjects=Count("id"))
        )

    selected_semester = request.GET.get("semester", "")
    subjects = Subject.objects.none()

    if selected_department:
        subjects = base_subjects.filter(
            department=selected_department,
            semester__lte=semester_limit
        ).order_by(
            "semester",
            "subject_code"
        )

        if selected_semester:
            try:
                semester_number = int(selected_semester)

                if 1 <= semester_number <= semester_limit:
                    subjects = subjects.filter(
                        semester=semester_number
                    )
                else:
                    selected_semester = ""

            except (TypeError, ValueError):
                selected_semester = ""

    # Total count for the student's own department.
    department_subject_count = 0

    if not is_staff_user and department_subject_counts:
        department_subject_count = (
            department_subject_counts[0]["total_subjects"]
        )

    context = {
        "departments": departments,
        "selected_department": selected_department,
        "selected_semester": selected_semester,
        "subjects": subjects,
        "semesters": range(1, semester_limit + 1),
        "is_superuser": is_superuser,
        "is_staff_user": is_staff_user,
        "current_semester": current_semester,
        "department_subject_counts": department_subject_counts,
        "department_subject_count": department_subject_count,
    }

    return render(
        request,
        "academics/course_details.html",
        context
    )


# --------------------------------------------------
# STAFF MARKS
# --------------------------------------------------

@login_required
def staff_marks(request):
    if not (request.user.is_staff or request.user.is_superuser):
        messages.error(
            request,
            "You are not authorized to manage student marks."
        )
        return redirect("dashboard")

    departments = (
        Subject.objects.filter(
            regulation="R23",
            is_active=True
        )
        .values_list("department", flat=True)
        .distinct()
        .order_by("department")
    )

    selected_department = request.GET.get(
        "department",
        request.POST.get("department", "")
    )

    if selected_department not in departments:
        selected_department = ""

    students = StudentProfile.objects.none()

    if selected_department:
        students = (
            StudentProfile.objects
            .filter(department=selected_department)
            .select_related("user")
            .order_by("student_id")
        )

    selected_student_id = request.GET.get(
        "student_id",
        request.POST.get("student_id", "")
    )

    selected_student = students.filter(
        student_id=selected_student_id
    ).first() if selected_student_id else None

    academic_record = None
    current_semester = None
    semester_number = None
    subjects = Subject.objects.none()
    marks = StudentMark.objects.none()
    selected_mark = None
    semester_summary = None
    cumulative_summary = None

    if selected_student:
        academic_record = StudentAcademicRecord.objects.filter(
            student=selected_student
        ).first()

        if academic_record:
            current_semester = academic_record.current_semester

            selected_semester = request.GET.get(
                "semester",
                request.POST.get("semester", str(current_semester))
            )

            try:
                semester_number = int(selected_semester)
            except (TypeError, ValueError):
                semester_number = current_semester

            if not 1 <= semester_number <= 8:
                semester_number = current_semester

            subjects = Subject.objects.filter(
                department=selected_student.department,
                regulation="R23",
                is_active=True,
                semester=semester_number
            ).order_by("subject_code")

            marks = (
                StudentMark.objects
                .filter(
                    student=selected_student,
                    semester=semester_number
                )
                .select_related("subject")
                .order_by("subject__subject_code")
            )

            edit_id = request.GET.get("edit")

            if edit_id:
                selected_mark = marks.filter(
                    pk=edit_id
                ).first()

            semester_summary = academic_record.get_semester_summary(
                semester_number
            )

            cumulative_summary = academic_record.get_cgpa_through(
                semester_number
            )

    if request.method == "POST":
        action = request.POST.get("action", "save")

        posted_department = request.POST.get("department", "")
        posted_student_id = request.POST.get("student_id", "")
        posted_semester = request.POST.get("semester", "")

        try:
            student = get_object_or_404(
                StudentProfile,
                student_id=posted_student_id,
                department=posted_department
            )

            academic_record = get_object_or_404(
                StudentAcademicRecord,
                student=student
            )

            semester = int(posted_semester)

            if not 1 <= semester <= 8:
                raise ValidationError(
                    "Select a valid semester between 1 and 8."
                )

            if action == "delete":
                mark = get_object_or_404(
                    StudentMark,
                    pk=request.POST.get("mark_id"),
                    student=student,
                    semester=semester
                )

                mark.delete()

                messages.success(
                    request,
                    "Student marks deleted successfully."
                )

            else:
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
                    if semester != academic_record.current_semester:
                        raise ValidationError(
                            "New marks can only be entered for the "
                            "student's current semester."
                        )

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
                    value = request.POST.get(
                        field_name,
                        ""
                    ).strip()

                    if not value:
                        return None

                    try:
                        return Decimal(value)

                    except InvalidOperation:
                        raise ValidationError(
                            f"Enter a valid number for "
                            f"{field_name.replace('_', ' ')}."
                        )

                mark.internal_test_1 = get_mark_value(
                    "internal_test_1"
                )

                mark.internal_test_2 = get_mark_value(
                    "internal_test_2"
                )

                mark.assignments = get_mark_value(
                    "assignments"
                )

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
                messages.error(
                    request,
                    error_message
                )

        return redirect(
            f"{reverse('academics:staff_marks')}?"
            f"{urlencode({
                'department': posted_department,
                'student_id': posted_student_id,
                'semester': posted_semester
            })}"
        )

    context = {
        "departments": departments,
        "selected_department": selected_department,
        "students": students,
        "selected_student": selected_student,
        "selected_student_id": selected_student_id,
        "current_semester": current_semester,
        "selected_semester": semester_number,
        "semesters": range(1, 9),
        "academic_record": academic_record,
        "subjects": subjects,
        "marks": marks,
        "selected_mark": selected_mark,
        "semester_summary": semester_summary,
        "cumulative_summary": cumulative_summary,
    }

    return render(
        request,
        "academics/staff_marks.html",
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
        "academics/student_marks.html",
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
        "academics/student_timetable.html",
        context
    )
