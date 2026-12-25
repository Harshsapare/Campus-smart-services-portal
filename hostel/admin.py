
from django.contrib import admin, messages
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import path, reverse
from django.core.exceptions import PermissionDenied
from django.http import Http404

from .models import HostelRequest, HOSTEL_NAMES


@admin.register(HostelRequest)
class HostelRequestAdmin(admin.ModelAdmin):

    change_list_template = "admin/hostel/hostelrequest/dashboard.html"
    change_form_template = "admin/hostel/hostelrequest/change_form.html"

    list_display = (
        "student",
        "request_type",
        "hostel_number",
        "floor",
        "room_number",
        "status",
        "created_at",
    )

    search_fields = (
        "student__username",
        "student__first_name",
        "student__last_name",
        "room_number",
        "description",
    )

    list_filter = (
        "request_type",
        "status",
        "hostel_number",
        "floor",
    )

    list_editable = ("status",)

    readonly_fields = (
        "student",
        "created_at",
        "updated_at",
    )

    list_select_related = ("student",)
    ordering = ("-created_at",)
    actions = None

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    # Disable adding hostel requests from Django Admin
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                "status/<str:status>/",
                self.admin_site.admin_view(self.status_list_view),
                name="hostel_hostelrequest_status",
            ),
            path(
                "request/<int:request_id>/",
                self.admin_site.admin_view(self.request_detail_view),
                name="hostel_hostelrequest_detail",
            ),
        ]

        return custom_urls + urls

    def changelist_view(self, request, extra_context=None):

        if not request.user.is_superuser:
            raise PermissionDenied

        context = {
            "title": "Hostel Requests Dashboard",
            "total_count": HostelRequest.objects.count(),

            "submitted_count": HostelRequest.objects.filter(
                status="Submitted"
            ).count(),

            "progress_count": HostelRequest.objects.filter(
                status="In Progress"
            ).count(),

            "resolved_count": HostelRequest.objects.filter(
                status="Resolved"
            ).count(),

            "rejected_count": HostelRequest.objects.filter(
                status="Rejected"
            ).count(),

            "category_count": HostelRequest.objects.values(
                "request_type"
            ).distinct().count(),

            "hostel_count": len(HOSTEL_NAMES),

            "status_urls": {
                status: reverse(
                    "admin:hostel_hostelrequest_status",
                    args=[status],
                )
                for status in [
                    "Submitted",
                    "In Progress",
                    "Resolved",
                    "Rejected",
                ]
            },
        }

        if extra_context:
            context.update(extra_context)

        return super().changelist_view(
            request,
            extra_context=context,
        )

    def status_list_view(self, request, status):

        if not request.user.is_superuser:
            raise PermissionDenied

        valid_statuses = dict(HostelRequest.STATUS_CHOICES)

        if status not in valid_statuses:
            raise Http404("Invalid request status.")

        requests = HostelRequest.objects.filter(
            status=status
        ).select_related(
            "student"
        ).order_by("-created_at")

        search_query = request.GET.get("q", "").strip()

        if search_query:
            requests = requests.filter(
                student__username__icontains=search_query
            ) | requests.filter(
                room_number__icontains=search_query
            ) | requests.filter(
                description__icontains=search_query
            )

        context = {
            **self.admin_site.each_context(request),
            "title": f"{status} Hostel Requests",
            "heading": f"{status} Hostel Requests",
            "status": status,
            "request_rows": requests,
            "search_query": search_query,
            "back_url": reverse(
                "admin:hostel_hostelrequest_changelist"
            ),
        }

        return render(
            request,
            "admin/hostel/hostelrequest/status_list.html",
            context,
        )

    def request_detail_view(self, request, request_id):

        if not request.user.is_superuser:
            raise PermissionDenied

        hostel_request = get_object_or_404(
            HostelRequest.objects.select_related("student"),
            pk=request_id,
        )

        if request.method == "POST":
            new_status = request.POST.get("status")

            if new_status in dict(HostelRequest.STATUS_CHOICES):
                hostel_request.status = new_status
                hostel_request.save(update_fields=["status", "updated_at"])
                messages.success(request, "Request status updated successfully.")
                return redirect(
                    "admin:hostel_hostelrequest_detail",
                    request_id=hostel_request.pk,
                )

        context = {
            **self.admin_site.each_context(request),
            "title": "Hostel Request Details",
            "hostel_request": hostel_request,
            "status_choices": HostelRequest.STATUS_CHOICES,
            "back_url": reverse(
                "admin:hostel_hostelrequest_status",
                args=[hostel_request.status],
            ),
        }

        return render(
            request,
            "admin/hostel/hostelrequest/request_detail.html",
            context,
        )
