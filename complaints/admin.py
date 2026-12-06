
from django.contrib import admin

from .models import Complaint


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "student",
        "category",
        "location",
        "status",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "title",
        "student__username",
        "student__first_name",
        "student__last_name",
        "location",
        "description",
    )

    list_filter = (
        "category",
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
