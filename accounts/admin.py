
from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin

from .models import StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "student_id",
        "user",
        "department",
        "year",
        "phone",
    )

    search_fields = (
        "student_id",
        "user__username",
        "user__email",
        "department",
        "phone",
    )

    list_filter = (
        "department",
        "year",
    )

    ordering = ("student_id",)


class CustomUserAdmin(UserAdmin):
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

    list_filter = (
        "is_staff",
        "is_superuser",
        "is_active",
    )


admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)
