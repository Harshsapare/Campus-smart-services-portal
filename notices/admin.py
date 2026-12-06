
from django import forms
from django.contrib import admin
from django.contrib.auth.models import User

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
    form = NoticeAdminForm

    list_display = (
        "title",
        "created_by",
        "created_at",
        "is_active",
    )

    search_fields = (
        "title",
        "content",
        "created_by__username",
    )

    list_filter = (
        "is_active",
        "created_at",
    )

    list_editable = ("is_active",)
    readonly_fields = ("created_at",)
    list_select_related = ("created_by",)
    ordering = ("-created_at",)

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
