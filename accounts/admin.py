
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.forms.models import BaseInlineFormSet
from django.utils.html import format_html
from django.urls import reverse

from .models import (
    StudentProfile,
    HotelManagerProfile,
    FeeRecord,
    FeePayment,
)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "student_id", "user", "department", "admission_year",
        "year", "phone", "graduated", "discontinued", "promotion_hold",
    )
    search_fields = (
        "student_id", "user__username", "user__first_name",
        "user__last_name", "user__email", "phone",
    )
    list_filter = (
        "department", "admission_year", "year",
        "graduated", "discontinued", "promotion_hold",
    )
    ordering = ("student_id",)


class HotelManagerProfileInline(admin.StackedInline):
    model = HotelManagerProfile
    extra = 0
    max_num = 1
    can_delete = False


class CustomUserAdmin(UserAdmin):
    list_display = (
        "username", "email", "first_name", "last_name",
        "is_staff", "is_superuser", "is_active",
    )
    search_fields = (
        "username", "email", "first_name", "last_name",
    )

    # Clean user-editing page: no Groups, User permissions or Important dates.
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
        (None, {
            "classes": ("wide",),
            "fields": (
                "username", "password1", "password2",
                "first_name", "last_name", "email",
                "is_active", "is_staff", "is_superuser",
            ),
        }),
    )

    readonly_fields = ("password_reset_link",)
    inlines = [HotelManagerProfileInline]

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


@admin.register(HotelManagerProfile)
class HotelManagerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")
    search_fields = (
        "user__username", "user__first_name", "user__last_name",
    )

    def has_add_permission(self, request):
        return not HotelManagerProfile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class FeePaymentInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()

        if any(self.errors):
            return

        total = Decimal("0.00")

        for form in self.forms:
            if not form.cleaned_data:
                continue

            if form.cleaned_data.get("DELETE", False):
                continue

            amount = form.cleaned_data.get("amount")

            if amount is not None:
                if amount <= Decimal("0.00"):
                    raise ValidationError(
                        "Payment amount must be greater than zero."
                    )
                total += amount

        if self.instance.pk and total > self.instance.total_fee:
            raise ValidationError(
                "Total payments cannot exceed the assigned fee."
            )


class FeePaymentInline(admin.TabularInline):
    model = FeePayment
    formset = FeePaymentInlineFormSet
    extra = 0
    fields = ("amount", "payment_date", "reference", "notes")

    def has_add_permission(self, request, obj=None):
        if obj and obj.pk:
            return obj.pending_amount > Decimal("0.00")
        return False


@admin.register(FeeRecord)
class FeeRecordAdmin(admin.ModelAdmin):
    list_display = (
        "student", "total_fee", "display_paid",
        "display_pending", "display_status", "due_date",
    )

    readonly_fields = ("dues_notice",)

    search_fields = (
        "student__student_id", "student__user__username",
        "student__user__first_name", "student__user__last_name",
    )

    list_filter = ("due_date",)
    inlines = [FeePaymentInline]

    @admin.display(description="Fee clearance notification")
    def dues_notice(self, obj):
        if not obj or not obj.pk:
            return "Save the fee record to view its payment status."

        if obj.pending_amount <= Decimal("0.00"):
            return format_html(
                '<div style="background:#d1fae5;color:#065f46;'
                'padding:12px 16px;border-radius:6px;'
                'font-weight:600;">{}</div>',
                "✓ All dues are cleared for this student.",
            )

        return format_html(
            '<div style="background:#fff7ed;color:#9a3412;'
            'padding:12px 16px;border-radius:6px;'
            'font-weight:600;">Pending fee: ₹{}</div>',
            obj.pending_amount,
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

    def save_related(self, request, form, formsets, change):
        with transaction.atomic():
            fee_record = FeeRecord.objects.select_for_update().get(
                pk=form.instance.pk
            )

            for formset in formsets:
                if formset.model != FeePayment:
                    continue

                total = Decimal("0.00")

                for payment_form in formset.forms:
                    if not payment_form.cleaned_data:
                        continue

                    if payment_form.cleaned_data.get("DELETE", False):
                        continue

                    amount = payment_form.cleaned_data.get("amount")

                    if amount is not None:
                        total += amount

                if total > fee_record.total_fee:
                    raise ValidationError(
                        "Total payments cannot exceed the assigned fee."
                    )

            super().save_related(request, form, formsets, change)


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    list_display = (
        "fee_record", "amount", "payment_date", "reference",
    )

    search_fields = (
        "fee_record__student__student_id",
        "fee_record__student__user__username",
        "fee_record__student__user__first_name",
        "fee_record__student__user__last_name",
        "reference",
    )

    list_filter = ("payment_date",)

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ("fee_record",)
        return ()

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            fee_record = FeeRecord.objects.select_for_update().get(
                pk=obj.fee_record_id
            )

            previous_amount = Decimal("0.00")

            if change:
                previous_amount = (
                    FeePayment.objects.filter(pk=obj.pk)
                    .values_list("amount", flat=True)
                    .first() or Decimal("0.00")
                )

            available_amount = fee_record.pending_amount + previous_amount

            if obj.amount <= Decimal("0.00"):
                raise ValidationError(
                    "Payment amount must be greater than zero."
                )

            if obj.amount > available_amount:
                raise ValidationError(
                    "Payment exceeds the remaining pending fee."
                )

            obj.full_clean()
            super().save_model(request, obj, form, change)


admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)
