from academics.models import StudentMark, StudentAcademicRecord
from decimal import Decimal
from urllib.parse import urlencode

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Q, Sum
from django.http import Http404
from django.forms.models import BaseInlineFormSet
from django.utils.html import format_html
from django.urls import path, reverse
from django.template.response import TemplateResponse

from .models import (
    StudentProfile,
    StudentFeeOverview,
    HotelManagerProfile,
    StaffProfile,
    FeeRecord,
    FeePayment,
    DEPARTMENT_CHOICES,
    YEAR_CHOICES,
)


# =========================================================
# MASTER ADMIN PERMISSION
# =========================================================

def is_master_admin(user):
    return (
        user
        and user.is_authenticated
        and user.is_active
        and user.is_staff
        and user.is_superuser
    )


# =========================================================
# STUDENT PROFILE ADMIN FORM
# =========================================================

class StudentProfileAdminForm(forms.ModelForm):
    current_semester = forms.ChoiceField(
        choices=[
            (1, "Semester 1"),
            (2, "Semester 2"),
            (3, "Semester 3"),
            (4, "Semester 4"),
            (5, "Semester 5"),
            (6, "Semester 6"),
            (7, "Semester 7"),
            (8, "Semester 8"),
        ],
        label="Current Semester",
    )

    class Meta:
        model = StudentProfile
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            record = StudentAcademicRecord.objects.filter(
                student=self.instance
            ).first()

            if record:
                self.fields["current_semester"].initial = record.current_semester
            else:
                self.fields["current_semester"].initial = 1


# =========================================================
# STUDENT MARK INLINE
# =========================================================

class StudentMarkInline(admin.TabularInline):
    model = StudentMark
    extra = 0
    show_change_link = True
    can_delete = False

    fields = (
        "subject",
        "semester",
        "internal_test_1",
        "internal_test_2",
        "assignments",
        "semester_exam_marks",
        "display_grand_total",
        "display_grade",
        "display_result",
        "mark_source",
    )

    readonly_fields = (
        "display_grand_total",
        "display_grade",
        "display_result",
    )

    ordering = ("semester", "subject__subject_code")

    @admin.display(description="Grand Total")
    def display_grand_total(self, obj):
        return obj.grand_total

    @admin.display(description="Grade")
    def display_grade(self, obj):
        return obj.grade

    @admin.display(description="Result")
    def display_result(self, obj):
        return obj.result_status


# =========================================================
# STUDENT PROFILE ADMIN
# =========================================================


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    change_form_template = "admin/accounts/studentprofile/change_form.html"

    form = StudentProfileAdminForm
    readonly_fields = ("year",)

    list_display = (
        "student_id",
        "user",
        "department",
        "admission_year",
        "year",
        "phone",
        "graduated",
    )

    search_fields = (
        "student_id",
        "user__username",
        "user__first_name",
        "user__last_name",
        "user__email",
        "phone",
    )

    list_filter = (
        "department",
        "admission_year",
        "year",
        "graduated",
    )

    ordering = ("student_id",)
    inlines = []

    # MASTER ADMIN PERMISSIONS
    def has_add_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_master_admin(request.user)

    # CUSTOM PAGE URLS

    def get_urls(self):
        custom_urls = [
            path(
                "department/<str:department>/",
                self.admin_site.admin_view(
                    self.department_years_view
                ),
                name="accounts_studentprofile_department_years",
            ),
            path(
                "department/<str:department>/year/<int:year>/",
                self.admin_site.admin_view(
                    self.department_year_students_view
                ),
                name="accounts_studentprofile_department_year_students",
            ),
        ]

        return custom_urls + super().get_urls()

    # FIRST PAGE: DEPARTMENT SELECTION

    def changelist_view(self, request, extra_context=None):
        if not is_master_admin(request.user):
            raise PermissionDenied

        departments = []

        for code, label in DEPARTMENT_CHOICES:
            departments.append({
                "code": code,
                "label": label,
                "count": StudentProfile.objects.filter(
                    department=code
                ).count(),
                "url": reverse(
                    "admin:accounts_studentprofile_department_years",
                    args=[code],
                ),
            })

        context = {
            **self.admin_site.each_context(request),
            "title": "Student Profiles",
            "opts": self.model._meta,
            "departments": departments,
            "has_add_permission": self.has_add_permission(request),
            "add_url": reverse(
                "admin:accounts_studentprofile_add"
            ),
        }

        return TemplateResponse(
            request,
            "admin/accounts/studentprofile/change_list.html",
            context,
        )

    # SECOND PAGE: YEAR SELECTION

    def department_years_view(self, request, department):
        if not is_master_admin(request.user):
            raise PermissionDenied

        valid_departments = dict(DEPARTMENT_CHOICES)

        if department not in valid_departments:
            raise Http404("Department not found.")

        years = []

        for value, label in YEAR_CHOICES:
            year_number = int(value)

            student_count = StudentProfile.objects.filter(
                department=department,
                year=year_number,
            ).count()

            years.append({
                "number": year_number,
                "name": label,
                "count": student_count,
            })

        context = {
            **self.admin_site.each_context(request),
            "title": "Select Academic Year",
            "opts": self.model._meta,
            "department": department,
            "department_name": valid_departments[department],
            "years": years,
            "back_url": reverse(
                "admin:accounts_studentprofile_changelist"
            ),
        }

        return TemplateResponse(
            request,
            "admin/accounts/studentprofile/years.html",
            context,
        )

    # THIRD PAGE: STUDENTS BY DEPARTMENT AND YEAR

    def department_year_students_view(
        self,
        request,
        department,
        year,
    ):
        if not is_master_admin(request.user):
            raise PermissionDenied

        valid_departments = dict(DEPARTMENT_CHOICES)

        valid_years = {
            int(value): label
            for value, label in YEAR_CHOICES
        }

        if department not in valid_departments:
            raise Http404("Department not found.")

        if year not in valid_years:
            raise Http404("Academic year not found.")

        students = (
            StudentProfile.objects
            .select_related("user")
            .filter(
                department=department,
                year=year,
            )
        )

        search = request.GET.get("q", "").strip()

        if search:
            students = students.filter(
                Q(student_id__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(phone__icontains=search)
                | Q(admission_year__icontains=search)
            )

        students = students.order_by("student_id")

        student_list = list(students)

        academic_records = {
            record.student_id: record.current_semester
            for record in StudentAcademicRecord.objects.filter(
                student_id__in=[
                    student.pk for student in student_list
                ]
            )
        }

        student_rows = []

        for student in student_list:
            student_rows.append({
                "student": student,
                "name": (
                    student.user.get_full_name()
                    or student.user.username
                ),
                "username": student.user.username,
                "email": student.user.email,
                "current_semester": academic_records.get(
                    student.pk,
                    "-",
                ),
                "change_url": reverse(
                    "admin:accounts_studentprofile_change",
                    args=[student.pk],
                ),
            })

        context = {
            **self.admin_site.each_context(request),
            "title": f"{valid_departments[department]} - {valid_years[year]} Students",
            "opts": self.model._meta,
            "department": department,
            "department_name": valid_departments[department],
            "year": year,
            "year_name": valid_years[year],
            "students": student_rows,
            "count": len(student_rows),
            "search": search,
            "back_url": reverse(
                "admin:accounts_studentprofile_department_years",
                args=[department],
            ),
        }

        return TemplateResponse(
            request,
            "admin/accounts/studentprofile/department_students.html",
            context,
        )

    # SAVE STUDENT AND ACADEMIC SEMESTER

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

        semester = int(form.cleaned_data["current_semester"])

        if semester in (1, 2):
            year = 1
        elif semester in (3, 4):
            year = 2
        elif semester in (5, 6):
            year = 3
        else:
            year = 4

        with transaction.atomic():
            StudentAcademicRecord.objects.update_or_create(
                student=obj,
                defaults={"current_semester": semester},
            )

            StudentProfile.objects.filter(pk=obj.pk).update(
                year=year
            )

        obj.year = year

    # DELETE ONE STUDENT AND LINKED USER

    def delete_model(self, request, obj):
        if not is_master_admin(request.user):
            raise PermissionDenied(
                "Only the master admin can delete students."
            )

        with transaction.atomic():
            linked_user = User.objects.get(pk=obj.user_id)

            if linked_user.is_superuser:
                raise PermissionDenied(
                    "A superuser account cannot be deleted through Student Profiles."
                )

            linked_user.delete()

    # BULK DELETE STUDENTS

    def delete_queryset(self, request, queryset):
        if not is_master_admin(request.user):
            raise PermissionDenied(
                "Only the master admin can delete students."
            )

        with transaction.atomic():
            user_ids = list(
                queryset.values_list("user_id", flat=True)
            )

            if User.objects.filter(
                id__in=user_ids,
                is_superuser=True,
            ).exists():
                raise PermissionDenied(
                    "A superuser account cannot be deleted through Student Profiles."
                )

            User.objects.filter(
                id__in=user_ids,
                is_superuser=False,
            ).delete()



# =========================================================
# ADMIN USER CREATION FORM
# =========================================================

class AdminUserCreationForm(UserCreationForm):

    ACCOUNT_TYPE_CHOICES = [
        ("STUDENT", "Student"),
        ("STAFF", "Staff"),
        ("HOTEL_MANAGER", "Hotel Manager"),
    ]

    account_type = forms.ChoiceField(
        choices=ACCOUNT_TYPE_CHOICES,
        label="Account Type",
        required=True,
    )

    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True)

    department = forms.ChoiceField(
        choices=DEPARTMENT_CHOICES,
        required=False,
    )

    student_id = forms.CharField(max_length=20, required=False)

    admission_year = forms.IntegerField(
        required=False,
        min_value=2000,
        max_value=2100,
    )

    year = forms.ChoiceField(
        choices=YEAR_CHOICES,
        required=False,
    )

    phone = forms.CharField(max_length=10, required=False)

    current_semester = forms.ChoiceField(
        choices=[(i, f"Semester {i}") for i in range(1, 9)],
        required=False,
    )

    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
        )

    class Media:
        js = ("admin/js/account_type.js",)

    def clean_email(self):
        email = self.cleaned_data["email"].strip()

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "This email address is already registered."
            )

        return email

    def clean(self):
        cleaned_data = super().clean()

        account_type = cleaned_data.get("account_type")
        phone = cleaned_data.get("phone")

        if account_type in ("STUDENT", "STAFF", "HOTEL_MANAGER"):
            if not phone:
                self.add_error(
                    "phone",
                    "Phone number is required.",
                )
            elif not phone.isdigit() or len(phone) != 10:
                self.add_error(
                    "phone",
                    "Enter a valid 10-digit phone number.",
                )

        if account_type == "STUDENT":
            required_fields = (
                "department",
                "student_id",
                "admission_year",
                "year",
                "current_semester",
            )

            for field in required_fields:
                if not cleaned_data.get(field):
                    self.add_error(
                        field,
                        "This field is required for students.",
                    )

            student_id = cleaned_data.get("student_id")

            if student_id and StudentProfile.objects.filter(
                student_id=student_id
            ).exists():
                self.add_error(
                    "student_id",
                    "This Student ID already exists.",
                )

        elif account_type == "STAFF":
            if not cleaned_data.get("department"):
                self.add_error(
                    "department",
                    "Department is required for staff.",
                )

        elif account_type == "HOTEL_MANAGER":
            request_user = getattr(
                getattr(self, "request", None),
                "user",
                None,
            )

            if not is_master_admin(request_user):
                raise ValidationError(
                    "Only the master admin can create a Hotel Manager."
                )

            if HotelManagerProfile.objects.exists():
                raise ValidationError(
                    "A Hotel Manager already exists."
                )

        return cleaned_data


# =========================================================
# HOTEL MANAGER INLINE FORM
# =========================================================

class HotelManagerProfileInlineForm(forms.ModelForm):

    assign_as_hotel_manager = forms.BooleanField(
        required=False,
        label="Assign this user as the Hotel Manager",
    )

    class Meta:
        model = HotelManagerProfile
        fields = ("assign_as_hotel_manager",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["assign_as_hotel_manager"].initial = bool(
            self.instance and self.instance.pk
        )

    def clean(self):
        cleaned_data = super().clean()

        if (
            self.instance
            and self.instance.pk
            and not cleaned_data.get("assign_as_hotel_manager")
            and not cleaned_data.get("DELETE", False)
        ):
            raise ValidationError(
                "To remove the Hotel Manager, use the Delete checkbox."
            )

        return cleaned_data


class HotelManagerProfileInlineFormSet(BaseInlineFormSet):

    def clean(self):
        super().clean()

        if any(self.errors):
            return

        assigning_manager = any(
            form.cleaned_data.get("assign_as_hotel_manager", False)
            and not form.cleaned_data.get("DELETE", False)
            for form in self.forms
            if form.cleaned_data
        )

        if not assigning_manager:
            return

        if self.instance.is_staff or self.instance.is_superuser:
            raise ValidationError(
                "A Hotel Manager cannot be a staff member or superuser."
            )

        another_manager_exists = (
            HotelManagerProfile.objects
            .exclude(user_id=self.instance.pk)
            .exists()
        )

        if another_manager_exists:
            raise ValidationError(
                "A Hotel Manager already exists. "
                "Remove the existing Hotel Manager before assigning another."
            )


class HotelManagerProfileInline(admin.StackedInline):
    model = HotelManagerProfile
    form = HotelManagerProfileInlineForm
    formset = HotelManagerProfileInlineFormSet

    extra = 1
    max_num = 1
    can_delete = True
    fields = ("assign_as_hotel_manager",)

    def get_extra(self, request, obj=None, **kwargs):
        if not is_master_admin(request.user):
            return 0

        if HotelManagerProfile.objects.exists():
            return 0

        return 1

    def has_view_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_add_permission(self, request, obj=None):
        return (
            is_master_admin(request.user)
            and not HotelManagerProfile.objects.exists()
        )

    def has_change_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_master_admin(request.user)


# =========================================================
# STAFF PROFILE INLINE
# =========================================================

class StaffProfileInline(admin.StackedInline):
    model = StaffProfile
    extra = 1
    max_num = 1
    can_delete = False
    fields = ("department",)

    def get_extra(self, request, obj=None, **kwargs):
        if obj and StaffProfile.objects.filter(user=obj).exists():
            return 0

        return 1

    def has_view_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_add_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_master_admin(request.user)


# =========================================================
# CUSTOM USER ADMIN + USER MANAGEMENT DASHBOARD
# =========================================================

class CustomUserAdmin(UserAdmin):

    add_form = AdminUserCreationForm

    add_form_template = "admin/auth/user/change_form.html"
    change_form_template = "admin/auth/user/change_form.html"

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "is_staff",
        "is_superuser",
        "is_active",
    )

    search_fields = (
        "username",
        "email",
        "first_name",
        "last_name",
    )

    fieldsets = (
        ("Login details", {
            "fields": ("username", "password_reset_link"),
        }),
        ("Personal information", {
            "fields": ("first_name", "last_name", "email"),
        }),
        ("Account status", {
            "fields": ("is_active", "is_staff", "is_superuser"),
        }),
    )

    add_fieldsets = (
        ("Account creation", {
            "classes": ("wide",),
            "fields": (
                "account_type",
                "username",
                "password1",
                "password2",
                "first_name",
                "last_name",
                "email",
            ),
        }),
        ("Account-specific details", {
            "classes": ("wide",),
            "fields": (
                "department",
                "student_id",
                "admission_year",
                "year",
                "current_semester",
                "phone",
            ),
        }),
    )

    readonly_fields = (
        "password_reset_link",
        "is_superuser",
    )

    inlines = [HotelManagerProfileInline]

    # REQUEST-AWARE ADD FORM

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)

        if obj is None:

            class RequestAwareForm(form):

                def __init__(self, *args, **form_kwargs):
                    self.request = request
                    super().__init__(*args, **form_kwargs)

            return RequestAwareForm

        return form

    # SELECT INLINE BASED ON USER TYPE

    def get_inlines(self, request, obj):
        if obj is None:
            return []

        if obj.is_superuser:
            return []

        if obj.is_staff:
            return [StaffProfileInline]

        return [HotelManagerProfileInline]

    # SAVE USER ACCOUNT

    def save_model(self, request, obj, form, change):
        if not change:
            account_type = form.cleaned_data["account_type"]
            obj.is_staff = account_type == "STAFF"
            obj.is_superuser = False

        super().save_model(request, obj, form, change)

    # CREATE RELATED PROFILE AFTER USER CREATION

    def save_related(self, request, form, formsets, change):
        with transaction.atomic():
            super().save_related(
                request,
                form,
                formsets,
                change,
            )

            if change:
                return

            user = form.instance
            account_type = form.cleaned_data["account_type"]

            if account_type == "STUDENT":
                student = StudentProfile.objects.create(
                    user=user,
                    student_id=form.cleaned_data["student_id"],
                    department=form.cleaned_data["department"],
                    admission_year=form.cleaned_data["admission_year"],
                    year=int(form.cleaned_data["year"]),
                    phone=form.cleaned_data["phone"],
                )

                semester = int(form.cleaned_data["current_semester"])

                StudentAcademicRecord.objects.update_or_create(
                    student=student,
                    defaults={"current_semester": semester},
                )

            elif account_type == "STAFF":
                StaffProfile.objects.create(
                    user=user,
                    department=form.cleaned_data["department"],
                )

            elif account_type == "HOTEL_MANAGER":
                if not is_master_admin(request.user):
                    raise PermissionDenied(
                        "Only the master admin can create a Hotel Manager."
                    )

                if HotelManagerProfile.objects.exists():
                    raise ValidationError(
                        "A Hotel Manager already exists."
                    )

                if user.is_staff or user.is_superuser:
                    raise ValidationError(
                        "A Hotel Manager cannot be staff or superuser."
                    )

                HotelManagerProfile.objects.create(
                    user=user,
                    phone=form.cleaned_data["phone"],
                )

    # CUSTOM DASHBOARD URLS

    def get_urls(self):
        custom_urls = [
            path(
                "all/",
                self.admin_site.admin_view(self.changelist_view),
                name="auth_user_all",
            ),
            path(
                "",
                self.admin_site.admin_view(self.users_dashboard),
                name="auth_user_dashboard",
            ),
            path(
                "students/",
                self.admin_site.admin_view(self.students_page),
                name="auth_user_students",
            ),
            path(
                "staff/",
                self.admin_site.admin_view(self.staff_page),
                name="auth_user_staff",
            ),
            path(
                "hotel-manager/",
                self.admin_site.admin_view(self.hotel_manager_page),
                name="auth_user_hotel_manager",
            ),
            path(
                "admins/",
                self.admin_site.admin_view(self.admins_page),
                name="auth_user_admins",
            ),
        ]

        return custom_urls + super().get_urls()

    def check_dashboard_permission(self, request):
        if not is_master_admin(request.user):
            raise PermissionDenied

    # MAIN USER DASHBOARD

    def users_dashboard(self, request):
        self.check_dashboard_permission(request)

        context = {
            **self.admin_site.each_context(request),
            "title": "User Management Dashboard",
            "student_count": StudentProfile.objects.count(),
            "staff_count": User.objects.filter(
                is_staff=True,
                is_superuser=False,
                hotel_manager_profile__isnull=True,
            ).count(),
            "hotel_manager_count": HotelManagerProfile.objects.count(),
            "admin_count": User.objects.filter(
                is_superuser=True
            ).count(),
        }

        return TemplateResponse(
            request,
            "admin/auth/user/user_dashboard.html",
            context,
        )

    # STUDENTS PAGE

    def students_page(self, request):
        self.check_dashboard_permission(request)

        students = StudentProfile.objects.select_related("user").all()
        search = request.GET.get("q", "").strip()

        if search:
            students = students.filter(
                Q(student_id__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(department__icontains=search)
                | Q(phone__icontains=search)
            )

        students = students.order_by("student_id")

        context = {
            **self.admin_site.each_context(request),
            "title": "Students",
            "students": students,
            "count": students.count(),
            "search": search,
        }

        return TemplateResponse(
            request,
            "admin/auth/user/students.html",
            context,
        )

    # STAFF PAGE

    def staff_page(self, request):
        self.check_dashboard_permission(request)

        staff_members = User.objects.filter(
            is_staff=True,
            is_superuser=False,
            hotel_manager_profile__isnull=True,
        ).select_related("staff_profile")

        search = request.GET.get("q", "").strip()

        if search:
            staff_members = staff_members.filter(
                Q(username__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
                | Q(staff_profile__department__icontains=search)
            )

        staff_members = staff_members.order_by("username")

        context = {
            **self.admin_site.each_context(request),
            "title": "Staff",
            "staff_members": staff_members,
            "count": staff_members.count(),
            "search": search,
        }

        return TemplateResponse(
            request,
            "admin/auth/user/staff.html",
            context,
        )

    # HOTEL MANAGER PAGE

    def hotel_manager_page(self, request):
        self.check_dashboard_permission(request)

        managers = HotelManagerProfile.objects.select_related("user").all()

        context = {
            **self.admin_site.each_context(request),
            "title": "Hotel Manager",
            "managers": managers,
            "count": managers.count(),
        }

        return TemplateResponse(
            request,
            "admin/auth/user/hotel_manager.html",
            context,
        )

    # ADMIN PAGE

    def admins_page(self, request):
        self.check_dashboard_permission(request)

        admins = User.objects.filter(
            is_superuser=True
        ).order_by("username")

        context = {
            **self.admin_site.each_context(request),
            "title": "Administrators",
            "admins": admins,
            "count": admins.count(),
        }

        return TemplateResponse(
            request,
            "admin/auth/user/admins.html",
            context,
        )

    # PASSWORD CHANGE LINK

    @admin.display(description="Password")
    def password_reset_link(self, obj):
        if not obj or not obj.pk:
            return "Save the user first."

        url = reverse(
            "admin:auth_user_password_change",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}">Change password</a>',
            url,
        )

    # USER DELETION PERMISSIONS

    def has_delete_permission(self, request, obj=None):
        if not is_master_admin(request.user):
            return False

        if obj and obj.is_superuser:
            return False

        return True

    # DELETE ONE USER

    def delete_model(self, request, obj):
        if not is_master_admin(request.user):
            raise PermissionDenied(
                "Only the master admin can delete users."
            )

        if obj.is_superuser:
            raise PermissionDenied(
                "A superuser account cannot be deleted."
            )

        with transaction.atomic():
            obj.delete()

    # DELETE MULTIPLE USERS

    def delete_queryset(self, request, queryset):
        if not is_master_admin(request.user):
            raise PermissionDenied(
                "Only the master admin can delete users."
            )

        with transaction.atomic():
            queryset.exclude(is_superuser=True).delete()


# =========================================================
# HIDE SEPARATE HOTEL MANAGER PROFILE ADMIN PAGE
# =========================================================

@admin.register(HotelManagerProfile)
class HotelManagerProfileAdmin(admin.ModelAdmin):

    def get_model_perms(self, request):
        return {}

    def has_add_permission(self, request):
        return is_master_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_master_admin(request.user)


# =========================================================
# HIDE SEPARATE STAFF PROFILE ADMIN PAGE
# =========================================================


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):

    def get_model_perms(self, request):
        return {}

    def has_add_permission(self, request):
        return is_master_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def delete_model(self, request, obj):
        if not is_master_admin(request.user):
            raise PermissionDenied(
                "Only the master admin can delete staff."
            )

        with transaction.atomic():
            linked_user = User.objects.get(pk=obj.user_id)

            if linked_user.is_superuser:
                raise PermissionDenied(
                    "A superuser account cannot be deleted."
                )

            linked_user.delete()

    def delete_queryset(self, request, queryset):
        if not is_master_admin(request.user):
            raise PermissionDenied(
                "Only the master admin can delete staff."
            )

        with transaction.atomic():
            user_ids = list(
                queryset.values_list("user_id", flat=True)
            )

            if User.objects.filter(
                pk__in=user_ids,
                is_superuser=True,
            ).exists():
                raise PermissionDenied(
                    "A superuser account cannot be deleted."
                )

            User.objects.filter(
                pk__in=user_ids,
                is_superuser=False,
            ).delete()



# =========================================================
# FEE PAYMENT INLINE FORMSET
# =========================================================

class FeePaymentInlineFormSet(BaseInlineFormSet):

    def clean(self):
        super().clean()

        if any(self.errors):
            return

        if not self.instance.pk:
            return

        # Only confirmed payments count towards the annual fee.
        confirmed_total = Decimal("0.00")

        for payment in FeePayment.objects.filter(
            fee_record=self.instance,
            status="CONFIRMED",
        ):
            confirmed_total += payment.amount

        if confirmed_total > self.instance.total_fee:
            raise ValidationError(
                "Confirmed payments cannot exceed the assigned annual fee."
            )


class FeePaymentInline(admin.TabularInline):
    model = FeePayment
    formset = FeePaymentInlineFormSet
    extra = 0
    can_delete = False

    fields = (
        "amount",
        "payment_method",
        "payment_date",
        "reference",
        "status",
        "notes",
    )

    readonly_fields = (
        "amount",
        "payment_method",
        "payment_date",
        "reference",
        "status",
        "notes",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).order_by(
            "-payment_date",
            "-created_at",
        )

    def has_add_permission(self, request, obj=None):
        return False


# =========================================================
# FEE RECORD ADMIN - NOT REGISTERED IN DJANGO ADMIN
# =========================================================

class FeeRecordAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "academic_year",
        "total_fee",
        "display_paid",
        "display_pending",
        "display_status",
        "due_date",
    )

    readonly_fields = ("dues_notice",)

    search_fields = (
        "student__student_id",
        "student__user__username",
        "student__user__first_name",
        "student__user__last_name",
    )

    list_filter = (
        "academic_year",
        "due_date",
    )

    ordering = (
        "student__student_id",
        "academic_year",
    )

    inlines = [FeePaymentInline]

    def get_model_perms(self, request):
        return {}

    @admin.display(description="Fee clearance notification")
    def dues_notice(self, obj):
        if not obj or not obj.pk:
            return "Save the fee record to view its payment status."

        if obj.pending_amount <= Decimal("0.00"):
            return format_html(
                '<div style="background:#d1fae5;color:#065f46;'
                'padding:12px 16px;border-radius:6px;'
                'font-weight:600;">{}</div>',
                "✓ All dues are cleared for this academic year.",
            )

        return format_html(
            '<div style="background:#fff7ed;color:#9a3412;'
            'padding:12px 16px;border-radius:6px;'
            'font-weight:600;">Pending fee: ₹{}</div>',
            f"{obj.pending_amount:,.2f}",
        )

    @admin.display(description="Paid")
    def display_paid(self, obj):
        return obj.paid_amount

    @admin.display(description="Pending")
    def display_pending(self, obj):
        return obj.pending_amount

    @admin.display(description="Status")
    def display_status(self, obj):
        return obj.payment_status


# =========================================================
# STUDENT FEE OVERVIEW ADMIN
# =========================================================

@admin.register(StudentFeeOverview)
class StudentFeeOverviewAdmin(admin.ModelAdmin):

    change_list_template = (
        "admin/accounts/studentfeeoverview/change_list.html"
    )

    change_form_template = (
        "admin/accounts/studentfeeoverview/change_form.html"
    )

    list_display = (
        "student_id",
        "display_name",
        "department",
        "year",
        "display_total_fee",
        "display_total_paid",
        "display_total_pending",
        "display_current_year_status",
        "display_overall_status",
    )

    search_fields = (
        "student_id",
        "user__username",
        "user__first_name",
        "user__last_name",
    )

    list_filter = (
        "department",
        "year",
    )

    ordering = ("student_id",)

    fields = (
        "student_id",
        "display_name",
        "department",
        "year",
        "display_fee_summary",
    )

    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user")

    @admin.display(description="Student name")
    def display_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    def get_fee_records(self, obj):
        from .views import get_student_fee_records
        return get_student_fee_records(obj)

    def get_totals(self, obj):
        records = list(self.get_fee_records(obj))

        total_fee = sum(
            (record.total_fee for record in records),
            Decimal("0.00"),
        )

        total_paid = sum(
            (record.paid_amount for record in records),
            Decimal("0.00"),
        )

        total_pending = sum(
            (record.pending_amount for record in records),
            Decimal("0.00"),
        )

        return records, total_fee, total_paid, total_pending

    @admin.display(description="Total fee")
    def display_total_fee(self, obj):
        return f"₹{self.get_totals(obj)[1]:,.2f}"

    @admin.display(description="Total paid")
    def display_total_paid(self, obj):
        return f"₹{self.get_totals(obj)[2]:,.2f}"

    @admin.display(description="Total pending")
    def display_total_pending(self, obj):
        return f"₹{self.get_totals(obj)[3]:,.2f}"

    @admin.display(description="Current Year Status")
    def display_current_year_status(self, obj):
        records = self.get_fee_records(obj)

        current_record = next(
            (
                record for record in records
                if record.academic_year == obj.year
            ),
            None,
        )

        if not current_record:
            return format_html(
                '<span style="color:#777;font-weight:700;">{}</span>',
                "Not Assigned",
            )

        if current_record.pending_amount <= Decimal("0.00"):
            return format_html(
                '<span style="color:#047857;font-weight:700;">{}</span>',
                "Fee Cleared",
            )

        if current_record.paid_amount > Decimal("0.00"):
            return format_html(
                '<span style="color:#b45309;font-weight:700;">{}</span>',
                "Partially Paid",
            )

        return format_html(
            '<span style="color:#dc2626;font-weight:700;">{}</span>',
            "Fee Pending",
        )

    @admin.display(description="Overall status")
    def display_overall_status(self, obj):
        records, total_fee, total_paid, total_pending = self.get_totals(obj)

        if not records:
            return "No fee records"

        if total_pending <= Decimal("0.00"):
            return format_html(
                '<span style="color:#047857;font-weight:700;">{}</span>',
                "Fee Cleared",
            )

        if total_paid > Decimal("0.00"):
            return format_html(
                '<span style="color:#b45309;font-weight:700;">{}</span>',
                "Partially Paid",
            )

        return format_html(
            '<span style="color:#dc2626;font-weight:700;">{}</span>',
            "Fee Pending",
        )

    @admin.display(description="Fee summary")
    def display_fee_summary(self, obj):
        records, total_fee, total_paid, total_pending = self.get_totals(obj)

        if not records:
            return "No academic-year fee records found."

        if total_pending <= Decimal("0.00"):
            return format_html(
                '<div style="background:#d1fae5;color:#065f46;'
                'padding:14px;border-radius:7px;font-weight:700;">{}</div>',
                "✓ All Academic-Year Fees Cleared!",
            )

        return format_html(
            '<div style="background:#fff7ed;color:#9a3412;'
            'padding:14px;border-radius:7px;">'
            '<b>Total fee:</b> ₹{} &nbsp; '
            '<b>Paid:</b> ₹{} &nbsp; '
            '<b>Pending:</b> ₹{}</div>',
            f"{total_fee:,.2f}",
            f"{total_paid:,.2f}",
            f"{total_pending:,.2f}",
        )

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)

        if obj:
            records = list(self.get_fee_records(obj))

            available_years = sorted(set(
                record.academic_year for record in records
            ))

            selected_year = request.GET.get("year")

            try:
                selected_year = int(selected_year)
            except (TypeError, ValueError):
                selected_year = obj.year

            if selected_year not in available_years and available_years:
                selected_year = available_years[0]

            selected_record = next(
                (
                    record for record in records
                    if record.academic_year == selected_year
                ),
                None,
            )

            base_url = reverse(
                "admin:accounts_studentfeeoverview_change",
                args=[obj.pk],
            )

            year_buttons = [
                {
                    "label": f"Year {year}",
                    "url": f"{base_url}?{urlencode({'year': year})}",
                    "selected": year == selected_year,
                }
                for year in available_years
            ]

            fee_details = None
            payment_history = []

            if selected_record:
                paid = selected_record.paid_amount
                pending = selected_record.pending_amount

                if pending <= Decimal("0.00"):
                    year_status = "Fee Cleared"
                    status_color = "#047857"
                elif paid > Decimal("0.00"):
                    year_status = "Partially Paid"
                    status_color = "#b45309"
                else:
                    year_status = "Fee Pending"
                    status_color = "#dc2626"

                fee_details = {
                    "year": selected_record.academic_year_name,
                    "total": selected_record.total_fee,
                    "paid": paid,
                    "pending": pending,
                    "due_date": selected_record.due_date,
                    "status": year_status,
                    "status_color": status_color,
                }

                payments = selected_record.payments.all().order_by(
                    "-payment_date",
                    "-created_at",
                )

                for payment in payments:
                    payment_history.append({
                        "date": payment.payment_date,
                        "amount": payment.amount,
                        "method": payment.payment_method,
                        "status": payment.status,
                        "reference": payment.reference or "-",
                    })

            extra_context = extra_context or {}

            extra_context.update({
                "year_buttons": year_buttons,
                "fee_details": fee_details,
                "payment_history": payment_history,
            })

        return super().change_view(
            request,
            object_id,
            form_url,
            extra_context=extra_context,
        )

    def get_urls(self):
        custom_urls = [
            path(
                "department/<str:department>/",
                self.admin_site.admin_view(
                    self.department_students_view
                ),
                name="accounts_studentfeeoverview_department_students",
            ),
        ]

        return custom_urls + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        departments = []

        for code, label in DEPARTMENT_CHOICES:
            departments.append({
                "code": code,
                "label": label,
                "count": self.model.objects.filter(
                    department=code
                ).count(),
            })

        extra_context = extra_context or {}
        extra_context["departments"] = departments

        return super().changelist_view(
            request,
            extra_context=extra_context,
        )

    def department_students_view(self, request, department):
        valid_departments = dict(DEPARTMENT_CHOICES)

        if department not in valid_departments:
            raise Http404("Department not found.")

        students = self.model.objects.select_related(
            "user"
        ).filter(
            department=department
        )

        search = request.GET.get("q", "").strip()

        if search:
            students = students.filter(
                Q(student_id__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(phone__icontains=search)
                | Q(admission_year__icontains=search)
                | Q(year__icontains=search)
            )

        students = students.order_by("student_id")

        student_rows = []

        for student in students:
            records, total_fee, total_paid, total_pending = (
                self.get_totals(student)
            )

            if not records:
                fee_status = "No Fee Records"
            elif total_pending <= Decimal("0.00"):
                fee_status = "Fee Cleared"
            elif total_paid > Decimal("0.00"):
                fee_status = "Partially Paid"
            else:
                fee_status = "Fee Pending"

            academic_record = StudentAcademicRecord.objects.filter(
                student_id=student.pk
            ).first()

            student_rows.append({
                "student": student,
                "name": (
                    student.user.get_full_name()
                    or student.user.username
                ),
                "username": student.user.username,
                "email": student.user.email,
                "current_semester": (
                    academic_record.current_semester
                    if academic_record else "-"
                ),
                "total_fee": total_fee,
                "total_paid": total_paid,
                "total_pending": total_pending,
                "fee_status": fee_status,
            })

        context = {
            **self.admin_site.each_context(request),
            "title": f"{valid_departments[department]} Students",
            "opts": self.model._meta,
            "department_code": department,
            "department_name": valid_departments[department],
            "students": student_rows,
            "count": len(student_rows),
            "search": search,
            "back_url": reverse(
                "admin:accounts_studentfeeoverview_changelist"
            ),
        }

        return TemplateResponse(
            request,
            "admin/accounts/studentfeeoverview/department_students.html",
            context,
        )


# =========================================================
# FEE PAYMENT ADMIN
# =========================================================

@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    change_list_template = "admin/accounts/feepayment/change_list.html"

    change_form_template = (
        "admin/accounts/feepayment/change_form.html"
    )

    list_display = (
        "fee_record",
        "display_student",
        "display_academic_year",
        "amount",
        "payment_method",
        "payment_date",
        "status",
        "reference",
    )

    search_fields = (
        "fee_record__student__student_id",
        "fee_record__student__user__username",
        "fee_record__student__user__first_name",
        "fee_record__student__user__last_name",
        "fee_record__student__user__email",
        "reference",
    )

    list_filter = (
        "payment_method",
        "status",
        "payment_date",
        "fee_record__academic_year",
    )

    ordering = ("-payment_date", "-created_at")
    readonly_fields = ("status",)

    # PERMISSIONS: MASTER ADMIN HAS FULL PAYMENT CONTROL

    def has_view_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_add_permission(self, request):
        return is_master_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_master_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_master_admin(request.user)

    # CUSTOM DEPARTMENT URL

    def get_urls(self):
        custom_urls = [
            path(
                "department/<str:department>/",
                self.admin_site.admin_view(
                    self.department_students_view
                ),
                name="accounts_feepayment_department_students",
            ),
        ]

        return custom_urls + super().get_urls()

    # DEPARTMENT SELECTION PAGE

    def changelist_view(self, request, extra_context=None):
        departments = []

        for code, label in DEPARTMENT_CHOICES:
            departments.append({
                "code": code,
                "label": label,
                "count": StudentProfile.objects.filter(
                    department=code
                ).count(),
                "url": reverse(
                    "admin:accounts_feepayment_department_students",
                    args=[code],
                ),
            })

        extra_context = extra_context or {}
        extra_context["departments"] = departments

        return super().changelist_view(
            request,
            extra_context=extra_context,
        )

    # DEPARTMENT STUDENTS PAGE

    def department_students_view(self, request, department):
        if not self.has_view_permission(request):
            raise PermissionDenied

        valid_departments = dict(DEPARTMENT_CHOICES)

        if department not in valid_departments:
            raise Http404("Department not found.")

        students = (
            StudentProfile.objects
            .select_related("user")
            .prefetch_related("fee_records__payments")
            .filter(department=department)
            .order_by("student_id")
        )

        search = request.GET.get("q", "").strip()

        if search:
            students = students.filter(
                Q(student_id__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(phone__icontains=search)
                | Q(admission_year__icontains=search)
                | Q(year__icontains=search)
            )

        student_rows = []

        for student in students:
            records = list(
                student.fee_records.all().order_by("academic_year")
            )

            total_fee = sum(
                (record.total_fee for record in records),
                Decimal("0.00"),
            )

            total_paid = sum(
                (record.paid_amount for record in records),
                Decimal("0.00"),
            )

            total_pending = sum(
                (record.pending_amount for record in records),
                Decimal("0.00"),
            )

            if not records:
                fee_status = "No Fee Records"
            elif total_pending <= Decimal("0.00"):
                fee_status = "Fee Cleared"
            elif total_paid > Decimal("0.00"):
                fee_status = "Partially Paid"
            else:
                fee_status = "Fee Pending"

            academic_record = StudentAcademicRecord.objects.filter(
                student_id=student.pk
            ).first()

            current_semester = (
                academic_record.current_semester
                if academic_record
                else "-"
            )

            # ALL FOUR YEARS' FEE DETAILS AND PAYMENT HISTORY

            fee_details = []

            for record in records:
                payment_history = []

                for payment in record.payments.all().order_by(
                    "payment_date",
                    "created_at",
                    "id",
                ):
                    payment_history.append({
                        "date": payment.payment_date,
                        "amount": payment.amount,
                        "method": payment.payment_method,
                        "status": payment.status,
                        "reference": payment.reference or "-",
                    })

                fee_details.append({
                    "year": record.academic_year,
                    "year_name": record.academic_year_name,
                    "total_fee": record.total_fee,
                    "paid_fee": record.paid_amount,
                    "pending_fee": record.pending_amount,
                    "status": record.payment_status,
                    "payment_history": payment_history,
                    "add_payment_url": (
                        reverse("admin:accounts_feepayment_add")
                        + f"?fee_record={record.pk}"
                    ),
                })

            student_rows.append({
                "student": student,
                "student_id": student.student_id,
                "name": (
                    student.user.get_full_name()
                    or student.user.username
                ),
                "username": student.user.username,
                "email": student.user.email,
                "department": student.department,
                "department_name": student.get_department_display(),
                "phone": student.phone,
                "admission_year": student.admission_year,
                "current_year": student.year,
                "current_year_name": student.academic_year_name,
                "current_semester": current_semester,
                "graduated": student.graduated,
                "total_fee": total_fee,
                "paid_fee": total_paid,
                "pending_fee": total_pending,
                "fee_status": fee_status,
                "fee_details": fee_details,
            })

        context = {
            **self.admin_site.each_context(request),
            "title": f"{valid_departments[department]} Students",
            "opts": self.model._meta,
            "department_code": department,
            "department_name": valid_departments[department],
            "students": student_rows,
            "count": len(student_rows),
            "search": search,
            "back_url": reverse(
                "admin:accounts_feepayment_changelist"
            ),
        }

        return TemplateResponse(
            request,
            "admin/accounts/feepayment/department_students.html",
            context,
        )

    # PRESELECT FEE RECORD WHEN ADDING PAYMENT

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)

        fee_record_id = request.GET.get("fee_record")

        if fee_record_id:
            if FeeRecord.objects.filter(pk=fee_record_id).exists():
                initial["fee_record"] = fee_record_id

        return initial

    # DISPLAY STUDENT AND ACADEMIC YEAR

    @admin.display(description="Student ID")
    def display_student(self, obj):
        return obj.fee_record.student.student_id

    @admin.display(description="Academic Year")
    def display_academic_year(self, obj):
        return obj.fee_record.academic_year_name

    # FEE RECORD DROPDOWN

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "fee_record":
            kwargs["queryset"] = (
                FeeRecord.objects
                .select_related("student", "student__user")
                .order_by(
                    "student__student_id",
                    "academic_year",
                )
            )

        return super().formfield_for_foreignkey(
            db_field,
            request,
            **kwargs,
        )

    # SAVE NEW PAYMENT WITH VALIDATION

    def save_model(self, request, obj, form, change):
        if change:
            raise PermissionDenied(
                "Existing payments cannot be edited."
            )

        with transaction.atomic():
            fee_record = (
                FeeRecord.objects
                .select_for_update()
                .get(pk=obj.fee_record_id)
            )

            available_amount = fee_record.pending_amount

            if obj.amount <= Decimal("0.00"):
                raise ValidationError(
                    "Payment amount must be greater than zero."
                )

            if obj.amount > available_amount:
                raise ValidationError(
                    "Payment exceeds the remaining pending fee."
                )

            obj.status = "CONFIRMED"
            obj.full_clean()

            super().save_model(
                request,
                obj,
                form,
                change,
            )

            self.message_user(
                request,
                "Payment saved and marked as confirmed.",
                messages.SUCCESS,
            )


# =========================================================
# REGISTER CUSTOM USER ADMIN
# =========================================================

admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)