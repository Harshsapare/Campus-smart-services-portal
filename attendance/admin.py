from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse

from .models import AttendanceRecordsLink, ManageAttendanceLink


class AttendanceSidebarLinkAdmin(admin.ModelAdmin):

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_model_perms(self, request):
        if request.user.is_superuser:
            return {
                "view": True,
            }
        return {}

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AttendanceRecordsLink)
class AttendanceRecordsLinkAdmin(AttendanceSidebarLinkAdmin):

    def changelist_view(self, request, extra_context=None):
        return HttpResponseRedirect(
            reverse("admin_attendance_records")
        )


@admin.register(ManageAttendanceLink)
class ManageAttendanceLinkAdmin(AttendanceSidebarLinkAdmin):

    def changelist_view(self, request, extra_context=None):
        return HttpResponseRedirect(
            reverse("admin_manage_attendance")
        )
