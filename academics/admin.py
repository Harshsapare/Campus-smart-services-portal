
from datetime import date
from urllib.parse import urlencode

from django.contrib import admin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.db import transaction
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from accounts.models import StudentProfile, DEPARTMENT_CHOICES, YEAR_CHOICES

from .models import (
    StudentAcademicRecord,
    SemesterPromotionSettings,
    SemesterPromotionHistory,
    Subject,
    StudentMark,
    Timetable,
)


@admin.register(StudentMark)
class StudentMarkAdmin(admin.ModelAdmin):
    change_form_template = "admin/academics/marks/studentmark_change_form.html"

    list_display = (
        "student", "subject", "semester",
        "internal_test_1", "internal_test_2",
        "assignments", "semester_exam_marks",
        "mark_source", "updated_at",
    )

    search_fields = (
        "student__student_id",
        "student__user__username",
        "student__user__first_name",
        "student__user__last_name",
        "subject__subject_code",
        "subject__subject_name",
    )

    list_filter = ("semester", "student__department", "mark_source")
    ordering = ("student__student_id", "semester", "subject__subject_code")
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Student and Subject", {
            "fields": ("student", "subject", "semester"),
        }),
        ("Internal Marks", {
            "fields": (
                "internal_test_1",
                "internal_test_2",
                "assignments",
            ),
        }),
        ("Semester Examination", {
            "fields": ("semester_exam_marks",),
        }),
        ("Record Information", {
            "fields": ("mark_source", "created_at", "updated_at"),
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj:
            fields.extend(["student", "subject", "semester"])
        return fields

    def get_urls(self):
        custom_urls = [
            path(
                "",
                self.admin_site.admin_view(self.department_list),
                name="academics_studentmark_department_index",
            ),
            path(
                "departments/<str:department>/years/",
                self.admin_site.admin_view(self.year_list),
                name="academics_studentmark_years",
            ),
            path(
                "departments/<str:department>/years/<int:year>/students/",
                self.admin_site.admin_view(self.student_list),
                name="academics_studentmark_students",
            ),
            path(
                "departments/<str:department>/years/<int:year>/students/<int:student_id>/semesters/",
                self.admin_site.admin_view(self.semester_list),
                name="academics_studentmark_semesters",
            ),
            path(
                "departments/<str:department>/years/<int:year>/students/<int:student_id>/semesters/<int:semester>/",
                self.admin_site.admin_view(self.marks_table),
                name="academics_studentmark_table",
            ),
        ]
        return custom_urls + super().get_urls()

    def _check_permission(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

    def department_list(self, request):
        self._check_permission(request)
        departments = [(code, name) for code, name in DEPARTMENT_CHOICES]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Select Department",
            "departments": departments,
        }

        return TemplateResponse(
            request,
            "admin/academics/marks/department_list.html",
            context,
        )

    def year_list(self, request, department):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)
        if department not in department_choices:
            raise Http404("Department not found")

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Select Year",
            "department": department,
            "department_name": department_choices[department],
            "years": YEAR_CHOICES,
        }

        return TemplateResponse(
            request,
            "admin/academics/marks/year_list.html",
            context,
        )

    def student_list(self, request, department, year):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)
        year_choices = dict(YEAR_CHOICES)

        if department not in department_choices or year not in year_choices:
            raise Http404("Invalid department or year")

        students = (
            StudentProfile.objects
            .filter(department=department, year=year)
            .select_related("user", "academic_record")
            .order_by("student_id")
        )

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Select Student",
            "department": department,
            "department_name": department_choices[department],
            "year": year,
            "year_name": year_choices[year],
            "students": students,
        }

        return TemplateResponse(
            request,
            "admin/academics/marks/student_list.html",
            context,
        )

    def _get_student(self, department, year, student_id):
        try:
            return (
                StudentProfile.objects
                .select_related("user", "academic_record")
                .get(
                    pk=student_id,
                    department=department,
                    year=year,
                )
            )
        except StudentProfile.DoesNotExist:
            raise Http404("Student not found")

    def semester_list(self, request, department, year, student_id):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)
        year_choices = dict(YEAR_CHOICES)

        if department not in department_choices or year not in year_choices:
            raise Http404("Invalid department or year")

        student = self._get_student(department, year, student_id)
        record = getattr(student, "academic_record", None)

        if not record:
            semesters = []
        else:
            current_semester = min(max(record.current_semester, 1), 8)
            semesters = list(range(1, current_semester + 1))

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Select Semester",
            "department": department,
            "department_name": department_choices[department],
            "year": year,
            "year_name": year_choices[year],
            "student": student,
            "semesters": semesters,
        }

        return TemplateResponse(
            request,
            "admin/academics/marks/semester_list.html",
            context,
        )

    def marks_table(self, request, department, year, student_id, semester):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)
        year_choices = dict(YEAR_CHOICES)

        if (
            department not in department_choices
            or year not in year_choices
            or semester not in range(1, 9)
        ):
            raise Http404("Invalid selection")

        student = self._get_student(department, year, student_id)
        record = getattr(student, "academic_record", None)

        if not record or semester > record.current_semester:
            raise Http404("Semester is not available for this student")

        subjects = Subject.objects.filter(
            department=student.department,
            regulation="R23",
            semester=semester,
            is_active=True,
            credits__gt=0,
        ).order_by("subject_code")

        marks = {
            mark.subject_id: mark
            for mark in StudentMark.objects.filter(
                student=student,
                semester=semester,
            ).select_related("subject")
        }

        compulsory = []
        elective_groups = {}

        for subject in subjects:
            if subject.elective_group:
                elective_groups.setdefault(
                    subject.elective_group, []
                ).append(subject)
            else:
                compulsory.append(subject)

        selected_subjects = list(compulsory)

        for group_subjects in elective_groups.values():
            selected = next(
                (
                    subject for subject in group_subjects
                    if subject.pk in marks
                ),
                group_subjects[0],
            )
            selected_subjects.append(selected)

        table_url = reverse(
            "admin:academics_studentmark_table",
            args=[department, year, student.pk, semester],
        )

        return_query = urlencode({"return_url": table_url})

        subject_rows = []

        for subject in selected_subjects:
            mark = marks.get(subject.pk)
            add_url = None
            edit_url = None

            if mark:
                edit_url = (
                    reverse(
                        "admin:academics_studentmark_change",
                        args=[mark.pk],
                    )
                    + f"?{return_query}"
                )

            elif semester == record.current_semester:
                add_params = urlencode({
                    "student": student.pk,
                    "subject": subject.pk,
                    "semester": semester,
                    "return_url": table_url,
                })

                add_url = (
                    reverse("admin:academics_studentmark_add")
                    + f"?{add_params}"
                )

            subject_rows.append({
                "subject": subject,
                "mark": mark,
                "edit_url": edit_url,
                "add_url": add_url,
                "can_add": bool(add_url),
            })

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"Semester {semester} Marks",
            "department_name": department_choices[department],
            "year_name": year_choices[year],
            "student": student,
            "semester": semester,
            "subject_rows": subject_rows,
            "back_url": reverse(
                "admin:academics_studentmark_semesters",
                args=[department, year, student.pk],
            ),
        }

        return TemplateResponse(
            request,
            "admin/academics/marks/marks_table.html",
            context,
        )

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)

        for field in ("student", "subject", "semester"):
            value = request.GET.get(field)
            if value:
                initial[field] = value

        return initial

    def render_change_form(
        self, request, context, add=False, change=False,
        form_url="", obj=None
    ):
        back_url = (
            request.POST.get("return_url")
            or request.GET.get("return_url")
        )

        if back_url and not url_has_allowed_host_and_scheme(
            url=back_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            back_url = None

        if not back_url and obj:
            back_url = reverse(
                "admin:academics_studentmark_department_index"
            )

        if not back_url:
            back_url = reverse(
                "admin:academics_studentmark_department_index"
            )

        context["back_url"] = back_url

        return super().render_change_form(
            request,
            context,
            add=add,
            change=change,
            form_url=form_url,
            obj=obj,
        )

    def save_model(self, request, obj, form, change):
        if not change:
            record = getattr(obj.student, "academic_record", None)

            if not record or obj.semester != record.current_semester:
                raise ValidationError(
                    "New marks can only be created for the student's current semester."
                )

        obj.mark_source = "STAFF"
        obj.full_clean()
        super().save_model(request, obj, form, change)


@admin.register(StudentAcademicRecord)
class StudentAcademicRecordAdmin(admin.ModelAdmin):
    list_display = (
        "department",
        "student_name",
        "student_id",
        "current_semester",
        "current_year",
        "updated_at",
    )

    search_fields = (
        "student__student_id",
        "student__user__username",
        "student__user__first_name",
        "student__user__last_name",
    )

    list_filter = ("student__department", "current_semester")
    ordering = ("student__department", "student__student_id")

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        custom_urls = [
            path(
                "",
                self.admin_site.admin_view(self.department_list),
                name="academics_studentacademicrecord_departments",
            ),
            path(
                "departments/<str:department>/students/",
                self.admin_site.admin_view(self.student_list),
                name="academics_studentacademicrecord_students",
            ),
            path(
                "departments/<str:department>/students/<int:student_id>/",
                self.admin_site.admin_view(self.student_detail),
                name="academics_studentacademicrecord_detail",
            ),
        ]

        return custom_urls + super().get_urls()

    def _check_permission(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

    def department_list(self, request):
        self._check_permission(request)

        departments = [
            {
                "code": code,
                "name": name,
                "url": reverse(
                    "admin:academics_studentacademicrecord_students",
                    args=[code],
                ),
            }
            for code, name in DEPARTMENT_CHOICES
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Student Academic Records - Select Department",
            "departments": departments,
        }

        return TemplateResponse(
            request,
            "admin/academics/shared/department_cards.html",
            context,
        )

    def student_list(self, request, department):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)

        if department not in department_choices:
            raise Http404("Department not found")

        students = (
            StudentProfile.objects
            .filter(
                department=department,
                academic_record__isnull=False,
            )
            .select_related("user", "academic_record")
            .order_by("student_id")
        )

        student_cards = [
            {
                "name": student.user.get_full_name() or student.user.username,
                "student_id": student.student_id,
                "url": reverse(
                    "admin:academics_studentacademicrecord_detail",
                    args=[department, student.pk],
                ),
            }
            for student in students
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"{department_choices[department]} - Students",
            "students": student_cards,
            "back_url": reverse(
                "admin:academics_studentacademicrecord_departments"
            ),
        }

        return TemplateResponse(
            request,
            "admin/academics/shared/student_cards.html",
            context,
        )

    def student_detail(self, request, department, student_id):
        self._check_permission(request)

        try:
            record = (
                StudentAcademicRecord.objects
                .select_related("student__user")
                .get(
                    student_id=student_id,
                    student__department=department,
                )
            )
        except StudentAcademicRecord.DoesNotExist:
            raise Http404("Student academic record not found")

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Student Academic Record",
            "record": record,
            "back_url": reverse(
                "admin:academics_studentacademicrecord_students",
                args=[department],
            ),
        }

        return TemplateResponse(
            request,
            "admin/academics/shared/academic_record_detail.html",
            context,
        )

    @admin.display(description="Department", ordering="student__department")
    def department(self, obj):
        return obj.student.get_department_display()

    @admin.display(
        description="Student Name",
        ordering="student__user__first_name",
    )
    def student_name(self, obj):
        return obj.student.user.get_full_name() or obj.student.user.username

    @admin.display(description="Student ID", ordering="student__student_id")
    def student_id(self, obj):
        return obj.student.student_id

    def save_model(self, request, obj, form, change):
        semester = obj.current_semester

        if semester in (1, 2):
            year = 1
        elif semester in (3, 4):
            year = 2
        elif semester in (5, 6):
            year = 3
        elif semester in (7, 8):
            year = 4
        else:
            raise ValidationError("Semester must be between 1 and 8.")

        with transaction.atomic():
            super().save_model(request, obj, form, change)
            StudentProfile.objects.filter(
                pk=obj.student_id
            ).update(year=year)



@admin.register(SemesterPromotionSettings)
class SemesterPromotionSettingsAdmin(admin.ModelAdmin):

    list_display = (
        "semester_transition_schedule",
        "marks_generation_schedule",
        "next_transition_date",
        "promotion_enabled",
        "last_run_for",
    )

    readonly_fields = (
        "semester_transition_schedule",
        "marks_generation_schedule",
        "next_transition_date",
        "promotion_enabled",
        "last_run_for",
        "updated_at",
    )

    fields = (
        "semester_transition_schedule",
        "marks_generation_schedule",
        "next_transition_date",
        "promotion_enabled",
        "last_run_for",
        "updated_at",
    )

    class Media:
        css = {
            "all": ("admin/css/semester_promotion_settings.css",)
        }

    class Media:
        css = {
            "all": ("admin/css/semester_promotion_settings.css",)
        }

    @admin.display(description="Semester transition dates")
    def semester_transition_schedule(self, obj):
        return "July 1 and December 16"

    @admin.display(description="Marks generation dates")
    def marks_generation_schedule(self, obj):
        return "June 30 and December 15"

    @admin.display(description="Next semester transition")
    def next_transition_date(self, obj):
        today = timezone.localdate()
        july_transition = date(today.year, 7, 1)
        december_transition = date(today.year, 12, 16)

        if today < july_transition:
            return july_transition

        if today < december_transition:
            return december_transition

        return date(today.year + 1, 7, 1)

    def has_add_permission(self, request):
        return not SemesterPromotionSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False



@admin.register(SemesterPromotionHistory)
class SemesterPromotionHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "department",
        "student_name",
        "student_id",
        "from_semester",
        "to_semester",
        "promoted_on",
    )

    search_fields = (
        "student__student_id",
        "student__user__username",
        "student__user__first_name",
        "student__user__last_name",
    )

    list_filter = (
        "student__department",
        "from_semester",
        "to_semester",
        "promoted_on",
    )

    ordering = (
        "student__department",
        "student__student_id",
        "-promoted_on",
    )

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        custom_urls = [
            path(
                "",
                self.admin_site.admin_view(self.department_list),
                name="academics_semesterpromotionhistory_departments",
            ),
            path(
                "departments/<str:department>/students/",
                self.admin_site.admin_view(self.student_list),
                name="academics_semesterpromotionhistory_students",
            ),
            path(
                "departments/<str:department>/students/<int:student_id>/",
                self.admin_site.admin_view(self.student_detail),
                name="academics_semesterpromotionhistory_detail",
            ),
        ]

        return custom_urls + super().get_urls()

    def _check_permission(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

    def department_list(self, request):
        self._check_permission(request)

        departments = [
            {
                "code": code,
                "name": name,
                "url": reverse(
                    "admin:academics_semesterpromotionhistory_students",
                    args=[code],
                ),
            }
            for code, name in DEPARTMENT_CHOICES
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Student Promotion History - Select Department",
            "departments": departments,
        }

        return TemplateResponse(
            request,
            "admin/academics/shared/department_cards.html",
            context,
        )

    def student_list(self, request, department):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)

        if department not in department_choices:
            raise Http404("Department not found")

        student_ids = (
            SemesterPromotionHistory.objects
            .filter(student__department=department)
            .values_list("student_id", flat=True)
            .distinct()
        )

        students = (
            StudentProfile.objects
            .filter(pk__in=student_ids)
            .select_related("user")
            .order_by("student_id")
        )

        student_cards = [
            {
                "name": student.user.get_full_name() or student.user.username,
                "student_id": student.student_id,
                "url": reverse(
                    "admin:academics_semesterpromotionhistory_detail",
                    args=[department, student.pk],
                ),
            }
            for student in students
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"{department_choices[department]} - Students",
            "students": student_cards,
            "back_url": reverse(
                "admin:academics_semesterpromotionhistory_departments"
            ),
        }

        return TemplateResponse(
            request,
            "admin/academics/shared/student_cards.html",
            context,
        )

    def student_detail(self, request, department, student_id):
        self._check_permission(request)

        try:
            student = StudentProfile.objects.select_related("user").get(
                pk=student_id,
                department=department,
            )
        except StudentProfile.DoesNotExist:
            raise Http404("Student not found")

        history = SemesterPromotionHistory.objects.filter(
            student=student
        ).order_by("-promoted_on", "-created_at")

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Student Promotion History",
            "student": student,
            "history": history,
            "back_url": reverse(
                "admin:academics_semesterpromotionhistory_students",
                args=[department],
            ),
        }

        return TemplateResponse(
            request,
            "admin/academics/shared/promotion_history_detail.html",
            context,
        )

    @admin.display(description="Department", ordering="student__department")
    def department(self, obj):
        return obj.student.get_department_display()

    @admin.display(
        description="Student Name",
        ordering="student__user__first_name",
    )
    def student_name(self, obj):
        return obj.student.user.get_full_name() or obj.student.user.username



@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    change_form_template = "admin/academics/subject/subject_change_form.html"

    list_display = (
        "subject_code",
        "subject_name",
        "department",
        "regulation",
        "semester",
        "credits",
        "subject_type",
        "course_category",
        "elective_group",
        "source_status",
        "is_active",
    )

    search_fields = ("subject_code", "subject_name")

    list_filter = (
        "department",
        "semester",
        "regulation",
        "subject_type",
        "course_category",
        "source_status",
        "is_active",
    )

    ordering = ("department", "semester", "subject_code")

    def get_urls(self):
        custom_urls = [
            path(
                "",
                self.admin_site.admin_view(self.department_list),
                name="academics_subject_department_index",
            ),
            path(
                "departments/<str:department>/",
                self.admin_site.admin_view(self.semester_list),
                name="academics_subject_department_list",
            ),
            path(
                "departments/<str:department>/semesters/<int:semester>/",
                self.admin_site.admin_view(self.subject_list),
                name="academics_subject_semester_list",
            ),
        ]

        return custom_urls + super().get_urls()

    def department_list(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

        departments = [
            {
                "code": code,
                "name": name,
                "url": reverse(
                    "admin:academics_subject_department_list",
                    args=[code],
                ),
            }
            for code, name in Subject._meta.get_field("department").choices
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Select Department",
            "departments": departments,
            "has_add_permission": self.has_add_permission(request),
        }

        return TemplateResponse(
            request,
            "admin/academics/subject/department_list.html",
            context,
        )

    def semester_list(self, request, department):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

        department_choices = dict(
            Subject._meta.get_field("department").choices
        )

        if department not in department_choices:
            raise Http404("Department not found")

        semesters = [
            {
                "number": number,
                "url": reverse(
                    "admin:academics_subject_semester_list",
                    args=[department, number],
                ),
            }
            for number in range(1, 9)
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"{department} Semesters",
            "department": department,
            "department_name": department_choices[department],
            "semesters": semesters,
        }

        return TemplateResponse(
            request,
            "admin/academics/subject/semester_list.html",
            context,
        )

    def subject_list(self, request, department, semester):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

        department_choices = dict(
            Subject._meta.get_field("department").choices
        )

        if department not in department_choices or semester not in range(1, 9):
            raise Http404("Invalid department or semester")

        subjects = Subject.objects.filter(
            department=department,
            semester=semester,
        ).order_by("subject_code")

        return_url = reverse(
            "admin:academics_subject_semester_list",
            args=[department, semester],
        )

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"{department} - Semester {semester} Subjects",
            "department": department,
            "semester": semester,
            "subjects": subjects,
            "has_add_permission": self.has_add_permission(request),
            "add_url": reverse("admin:academics_subject_add"),
            "return_url": return_url,
        }

        return TemplateResponse(
            request,
            "admin/academics/subject/semester_subjects.html",
            context,
        )

    def render_change_form(
        self, request, context, add=False, change=False,
        form_url="", obj=None
    ):
        back_url = (
            request.POST.get("return_url")
            or request.GET.get("return_url")
        )

        if back_url and not url_has_allowed_host_and_scheme(
            url=back_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            back_url = None

        if not back_url and obj:
            back_url = reverse(
                "admin:academics_subject_department_index"
            )

        if not back_url:
            back_url = reverse(
                "admin:academics_subject_department_index"
            )

        context["back_url"] = back_url

        return super().render_change_form(
            request,
            context,
            add=add,
            change=change,
            form_url=form_url,
            obj=obj,
        )



# ==================================================
# UNIFIED TIMETABLE MANAGEMENT
# ==================================================

@admin.register(Timetable)
class TimetableAdmin(admin.ModelAdmin):
    list_display = (
        "department",
        "semester_display",
        "timetable_type_display",
        "day_display",
        "period_display",
        "subject",
        "start_time",
        "end_time",
    )

    list_filter = (
        "department",
        "semester",
        "timetable_type",
        "day",
    )

    search_fields = (
        "subject__subject_code",
        "subject__subject_name",
        "title",
        "description",
    )

    ordering = (
        "department",
        "semester",
        "day",
        "period",
        "start_time",
    )

    list_select_related = ("subject",)
    list_per_page = 100

    fieldsets = (
        ("Academic Details", {
            "fields": (
                "department",
                "semester",
                "subject",
                "timetable_type",
            ),
        }),
        ("Class Schedule", {
            "fields": (
                "day",
                "period",
            ),
        }),
        ("Project / Internship Schedule", {
            "fields": (
                "title",
                "description",
                "start_time",
                "end_time",
            ),
        }),
    )

    change_form_template = (
        "admin/academics/timetable/change_form.html"
    )

    def get_urls(self):
        custom_urls = [
            path(
                "",
                self.admin_site.admin_view(self.department_list),
                name="academics_timetable_departments",
            ),
            path(
                "departments/<str:department>/",
                self.admin_site.admin_view(self.department_timetables),
                name="academics_timetable_department",
            ),
        ]

        return custom_urls + super().get_urls()

    def _check_permission(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied

    def department_list(self, request):
        self._check_permission(request)

        departments = [
            {
                "code": code,
                "name": name,
                "url": reverse(
                    "admin:academics_timetable_department",
                    args=[code],
                ),
            }
            for code, name in DEPARTMENT_CHOICES
        ]

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Timetables - Select Department",
            "departments": departments,
        }

        return TemplateResponse(
            request,
            "admin/academics/timetable/department_list.html",
            context,
        )

    def department_timetables(self, request, department):
        self._check_permission(request)

        department_choices = dict(DEPARTMENT_CHOICES)

        if department not in department_choices:
            raise Http404("Department not found")

        day_names = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
        ]

        semester_sections = []

        for semester in range(1, 9):
            entries = list(
                Timetable.objects
                .filter(
                    department=department,
                    semester=semester,
                )
                .select_related("subject")
                .order_by(
                    "day",
                    "period",
                    "start_time",
                    "subject__subject_code",
                )
            )

            class_entries = [
                entry for entry in entries
                if entry.timetable_type == "CLASS"
            ]

            activities = [
                entry for entry in entries
                if entry.timetable_type != "CLASS"
            ]

            timetable_by_slot = {
                (entry.day, entry.period): entry
                for entry in class_entries
            }

            days = []

            for day_number, day_name in enumerate(day_names):
                days.append({
                    "name": day_name,
                    "periods": [
                        timetable_by_slot.get((day_number, period))
                        for period in range(1, 7)
                    ],
                })

            activity_days = []

            for day_number, day_name in enumerate(day_names):
                day_activities = [
                    activity for activity in activities
                    if activity.day == day_number
                ]

                if day_activities:
                    activity_days.append({
                        "name": day_name,
                        "activities": day_activities,
                    })

            semester_sections.append({
                "semester": semester,
                "entries": entries,
                "count": len(entries),
                "days": days,
                "has_classes": bool(class_entries),
                "activity_days": activity_days,
                "has_activities": bool(activities),
            })

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"{department_choices[department]} Timetables",
            "department": department,
            "department_name": department_choices[department],
            "semester_sections": semester_sections,
            "add_url": reverse("admin:academics_timetable_add"),
            "back_url": reverse("admin:academics_timetable_departments"),
            "has_add_permission": self.has_add_permission(request),
            "has_change_permission": self.has_change_permission(request),
            "has_delete_permission": self.has_delete_permission(request),
        }

        return TemplateResponse(
            request,
            "admin/academics/timetable/department_timetables.html",
            context,
        )

    @admin.display(description="Department", ordering="department")
    def department(self, obj):
        return obj.get_department_display()

    @admin.display(description="Semester", ordering="semester")
    def semester_display(self, obj):
        return f"Semester {obj.semester}"

    @admin.display(description="Type")
    def timetable_type_display(self, obj):
        return obj.get_timetable_type_display()

    @admin.display(description="Day", ordering="day")
    def day_display(self, obj):
        return obj.get_day_display()

    @admin.display(description="Period", ordering="period")
    def period_display(self, obj):
        if obj.period is None:
            return "Activity schedule"

        return obj.get_period_display()

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)

        for field in ("department", "semester"):
            value = request.GET.get(field)
            if value:
                initial[field] = value

        return initial

    def save_model(self, request, obj, form, change):
        obj.full_clean()
        super().save_model(request, obj, form, change)
