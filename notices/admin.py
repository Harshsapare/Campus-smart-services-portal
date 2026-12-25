
from django import forms
from django.contrib import admin
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.urls import path, reverse

from accounts.models import DEPARTMENT_CHOICES
from .models import Notice


class NoticeAdminForm(forms.ModelForm):
    created_by = forms.ModelChoiceField(
        queryset=User.objects.filter(is_superuser=True),
        widget=forms.Select,
        label="Created By",
    )

    class Meta:
        model = Notice
        fields = "__all__"


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    change_form_template = "admin/notices/notice/change_form.html"

    form = NoticeAdminForm

    change_list_template = "admin/notices/notice/dashboard.html"

    list_display = (
        "title",
        "created_by",
        "audience",
        "department",
        "created_at",
        "is_active",
    )

    search_fields = (
        "title",
        "content",
        "created_by__username",
        "department",
    )

    list_filter = (
        "audience",
        "department",
        "is_active",
        "created_at",
    )

    list_editable = ("is_active",)
    readonly_fields = ("created_at",)
    list_select_related = ("created_by",)
    ordering = ("-created_at",)
    list_per_page = 25

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                "overall/",
                self.admin_site.admin_view(self.overall_notices_view),
                name="notices_overall",
            ),
            path(
                "department/",
                self.admin_site.admin_view(self.department_notices_view),
                name="notices_department",
            ),
            path(
                "all-departments/",
                self.admin_site.admin_view(self.all_departments_view),
                name="notices_all_departments",
            ),
        ]

        return custom_urls + urls

    def changelist_view(self, request, extra_context=None):
        if not request.user.is_superuser:
            raise PermissionDenied

        notices = Notice.objects.all()

        department_count = notices.filter(
            audience="DEPARTMENT",
            is_active=True,
        ).values("department").distinct().count()

        context = {
            "title": "Notices Management Dashboard",

            "overall_count": notices.count(),

            "department_count": department_count,

            "notice_published_count": notices.filter(
                is_active=True
            ).count(),

            "notice_draft_count": notices.filter(
                is_active=False
            ).count(),

            "overall_url": reverse("admin:notices_overall"),
            "departments_url": reverse("admin:notices_department"),
            "published_url": reverse("admin:notices_all_departments"),
            "add_url": reverse("admin:notices_notice_add"),
        }

        if extra_context:
            context.update(extra_context)

        return super().changelist_view(
            request,
            extra_context=context,
        )

    def get_notice_context(self, request, title, queryset):
        search_query = request.GET.get("q", "").strip()

        # Search notices
        if search_query:
            queryset = queryset.filter(
                title__icontains=search_query
            ) | queryset.filter(
                content__icontains=search_query
            ) | queryset.filter(
                department__icontains=search_query
            ) | queryset.filter(
                created_by__username__icontains=search_query
            )

        # Filter published notices and drafts
        status = request.GET.get("status", "").strip().lower()

        if status == "published":
            queryset = queryset.filter(is_active=True)

        elif status == "draft":
            queryset = queryset.filter(is_active=False)

        return {
            **self.admin_site.each_context(request),
            "title": title,
            "heading": title,
            "notices": queryset.select_related(
                "created_by"
            ).order_by("-created_at"),
            "search_query": search_query,
            "status": status,
            "add_url": reverse("admin:notices_notice_add"),
            "back_url": reverse("admin:notices_notice_changelist"),
        }

    def overall_notices_view(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied

        context = self.get_notice_context(
            request,
            "Overall Notices",
            Notice.objects.all(),
        )

        return render(
            request,
            "admin/notices/notice/overall_notices.html",
            context,
        )

    def department_notices_view(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied

        department_data = []

        for department_code, department_name in DEPARTMENT_CHOICES:
            count = Notice.objects.filter(
                audience="DEPARTMENT",
                department=department_code,
            ).count()

            department_data.append({
                "code": department_code,
                "name": department_name,
                "count": count,
            })

        context = {
            **self.admin_site.each_context(request),
            "title": "Department Notices",
            "heading": "Department Notices",
            "departments": department_data,
            "total_count": Notice.objects.filter(
                audience="DEPARTMENT"
            ).count(),
            "back_url": reverse("admin:notices_notice_changelist"),
            "add_url": reverse("admin:notices_notice_add"),
        }

        return render(
            request,
            "admin/notices/notice/department_notices.html",
            context,
        )

    def all_departments_view(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied

        context = self.get_notice_context(
            request,
            "All Department Notices",
            Notice.objects.filter(audience="ALL"),
        )

        return render(
            request,
            "admin/notices/notice/all_department_notices.html",
            context,
        )
