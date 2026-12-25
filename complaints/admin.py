
from django.contrib import admin, messages
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from django.http import Http404
from django.core.exceptions import PermissionDenied
from django.contrib.auth import get_user_model
from accounts.models import StudentProfile

from .models import (
    Complaint,
    ManagementComplaint,
    DepartmentComplaint,
)


class ComplaintAdminBase(admin.ModelAdmin):

    change_form_template = "admin/complaints/complaint/change_form.html"

    STATUS_VALUES = (
        "Submitted",
        "In Progress",
        "Resolved",
        "Rejected",
    )

    STATUS_KEYS = {
        "Submitted": "Submitted",
        "In Progress": "InProgress",
        "Resolved": "Resolved",
        "Rejected": "Rejected",
    }

    dashboard_heading = "Complaints Dashboard"

    # Disable adding complaints from Django Admin
    def has_add_permission(self, request):
        return False

    list_display = (
        "id",
        "title",
        "category",
        "issue",
        "department",
        "destination",
        "status",
        "created_at",
    )

    search_fields = (
        "title",
        "student__username",
        "student__first_name",
        "student__last_name",
        "student__email",
        "issue",
        "department",
        "location",
        "description",
    )

    list_filter = (
        "category",
        "issue",
        "department",
        "destination",
        "status",
        "created_at",
    )

    list_editable = ("status",)

    readonly_fields = (
        "student_details",
        "title",
        "category",
        "issue",
        "description",
        "location",
        "destination",
        "created_at",
        "updated_at",
    )

    fields = (
        "student_details",
        "title",
        "category",
        "issue",
        "description",
        "location",
        "destination",
        "status",
        "response",
        "responded_by",
        "created_at",
        "updated_at",
    )

    list_select_related = ("student", "responded_by")
    ordering = ("-created_at",)
    list_per_page = 25

    def formfield_for_foreignkey(self, db_field, request, **kwargs):

        if db_field.name == "responded_by":
            User = get_user_model()
            kwargs["queryset"] = User.objects.filter(is_staff=True)

        formfield = super().formfield_for_foreignkey(
            db_field,
            request,
            **kwargs,
        )

        if db_field.name == "responded_by" and formfield:
            formfield.label = "Responded By (Admin)"

        return formfield

    def get_urls(self):
        urls = super().get_urls()
        opts = self.model._meta

        custom_urls = [
            path(
                "status/<str:status>/",
                self.admin_site.admin_view(self.status_view),
                name=f"{opts.app_label}_{opts.model_name}_status",
            ),
        ]

        return custom_urls + urls

    def status_view(self, request, status):

        if status not in self.STATUS_VALUES:
            raise Http404("Invalid complaint status.")

        if not self.has_view_permission(request):
            raise PermissionDenied

        queryset = self.get_queryset(request)

        if request.method == "POST":

            if not self.has_change_permission(request):
                raise PermissionDenied

            complaint = get_object_or_404(
                queryset,
                pk=request.POST.get("complaint_id"),
            )

            if not self.has_change_permission(request, complaint):
                raise PermissionDenied

            new_status = request.POST.get("new_status")

            if new_status not in self.STATUS_VALUES:
                messages.error(request, "Invalid complaint status.")
                return redirect(request.path)

            complaint.status = new_status
            complaint.save(update_fields=["status"])

            messages.success(
                request,
                f"Complaint #{complaint.pk} status updated successfully.",
            )

            opts = self.model._meta

            return redirect(
                reverse(
                    f"admin:{opts.app_label}_{opts.model_name}_status",
                    kwargs={"status": new_status},
                )
            )

        complaints = list(
            queryset.filter(status=status).select_related(
                "student",
                "responded_by",
            )
        )

        profiles = StudentProfile.objects.filter(
            user_id__in=[
                complaint.student_id for complaint in complaints
            ]
        )

        profiles_by_user = {
            profile.user_id: profile for profile in profiles
        }

        opts = self.model._meta
        complaint_rows = []

        for complaint in complaints:

            profile = profiles_by_user.get(complaint.student_id)

            complaint_rows.append({
                "complaint": complaint,

                "student_name": (
                    complaint.student.get_full_name()
                    or complaint.student.username
                ),

                "student_id": (
                    profile.student_id
                    if profile else "Not available"
                ),

                "department": (
                    profile.department
                    if profile else (
                        complaint.department or "Not available"
                    )
                ),

                "change_url": reverse(
                    f"admin:{opts.app_label}_{opts.model_name}_change",
                    args=[complaint.pk],
                ),
            })

        context = {
            **self.admin_site.each_context(request),

            "opts": opts,
            "title": f"{status} Complaints",
            "dashboard_heading": self.dashboard_heading,
            "selected_status": status,
            "complaint_rows": complaint_rows,
            "overall_count": len(complaints),

            "dashboard_url": reverse(
                f"admin:{opts.app_label}_{opts.model_name}_changelist"
            ),

            "change_permission": self.has_change_permission(request),
            "status_values": self.STATUS_VALUES,
        }

        return render(
            request,
            "admin/complaints/complaint/status_list.html",
            context,
        )

    @admin.display(description="Student Information")
    def student_details(self, obj):

        if not obj or not obj.student:
            return "Student information unavailable."

        user = obj.student
        profile = StudentProfile.objects.filter(user=user).first()

        return format_html(
            """
            <div style="
                background:var(--darkened-bg,#f8fafc);
                border:1px solid var(--hairline-color,#dbe2ea);
                border-radius:12px;
                padding:20px;
                max-width:850px;
            ">
                <h2>Student Details</h2>
                <p><b>Name:</b> {}</p>
                <p><b>Student ID:</b> {}</p>
                <p><b>Department:</b> {}</p>
            </div>
            """,
            user.get_full_name() or user.username,
            profile.student_id if profile else "Not available",
            profile.department if profile else "Not available",
        )

    def changelist_view(self, request, extra_context=None):

        queryset = self.get_queryset(request)
        status_counts = {}

        for status, key in self.STATUS_KEYS.items():
            status_counts[key] = queryset.filter(
                status=status
            ).count()

        opts = self.model._meta
        status_urls = {}

        for status, key in self.STATUS_KEYS.items():
            status_urls[key] = reverse(
                f"admin:{opts.app_label}_{opts.model_name}_status",
                kwargs={"status": status},
            )

        extra_context = extra_context or {}

        extra_context["status_counts"] = status_counts
        extra_context["overall_count"] = queryset.count()
        extra_context["status_urls"] = status_urls
        extra_context["dashboard_heading"] = self.dashboard_heading

        return super().changelist_view(
            request,
            extra_context=extra_context,
        )


@admin.register(Complaint)
class ComplaintAdmin(ComplaintAdminBase):

    dashboard_heading = "Complaints Dashboard"

    change_list_template = (
        "admin/complaints/complaint/change_list.html"
    )


@admin.register(ManagementComplaint)
class ManagementComplaintAdmin(ComplaintAdminBase):

    dashboard_heading = "Management Complaints Dashboard"

    change_list_template = (
        "admin/complaints/complaint/management_change_list.html"
    )

    list_display = (
        "id",
        "title",
        "category",
        "issue",
        "status",
        "created_at",
    )

    list_filter = (
        "category",
        "issue",
        "status",
        "created_at",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            destination="MANAGEMENT"
        )


@admin.register(DepartmentComplaint)
class DepartmentComplaintAdmin(ComplaintAdminBase):

    dashboard_heading = "Department Complaints Dashboard"

    change_list_template = (
        "admin/complaints/complaint/department_change_list.html"
    )

    list_display = (
        "id",
        "title",
        "category",
        "issue",
        "department",
        "status",
        "created_at",
    )

    list_filter = (
        "department",
        "issue",
        "status",
        "created_at",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            destination="DEPARTMENT"
        )
