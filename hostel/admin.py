
from django.contrib import admin

from .models import HostelRequest


@admin.register(HostelRequest)
class HostelRequestAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "request_type",
        "room_number",
        "status",
        "created_at",
        "updated_at",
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
        "created_at",
    )

    list_editable = ("status",)

    readonly_fields = (
        "student",
        "created_at",
        "updated_at",
    )

    list_select_related = ("student",)

    ordering = ("-created_at",)
