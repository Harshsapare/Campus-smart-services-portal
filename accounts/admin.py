
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib import admin, messages
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.forms.models import BaseInlineFormSet
from django.utils.html import format_html, format_html_join
from django.urls import reverse

from .models import (
    StudentProfile,
    StudentFeeOverview,
    HotelManagerProfile,
    FeeRecord,
    FeePayment,
)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "student_id",
        "user",
        "department",
        "admission_year",
        "year",
        "phone",
        "graduated",
        "discontinued",
        "promotion_hold",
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
        "discontinued",
        "promotion_hold",
    )

    ordering = ("student_id",)


class HotelManagerProfileInline(admin.StackedInline):
    model = HotelManagerProfile
    extra = 0
    max_num = 1
    can_delete = False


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
                "username",
                "password1",
                "password2",
                "first_name",
                "last_name",
                "email",
                "is_active",
                "is_staff",
                "is_superuser",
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
        "user__username",
        "user__first_name",
        "user__last_name",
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

        if self.instance.pk:
            existing_payments = (
                FeePayment.objects
                .filter(fee_record=self.instance)
                .exclude(
                    pk__in=[
                        form.instance.pk
                        for form in self.forms
                        if form.instance.pk
                        and form.cleaned_data
                        and not form.cleaned_data.get("DELETE", False)
                    ]
                )
            )

            existing_total = sum(
                existing_payments.values_list("amount", flat=True),
                Decimal("0.00"),
            )

            if total + existing_total > self.instance.total_fee:
                raise ValidationError(
                    "Total recorded payments cannot exceed the assigned fee."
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


@admin.register(FeeRecord)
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


@admin.register(StudentFeeOverview)
class StudentFeeOverviewAdmin(admin.ModelAdmin):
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
        # Reuse the exact fee-record generation logic used by the dashboard.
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
            available_years = [
                record.academic_year for record in records
            ]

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


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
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

    @admin.display(description="Student ID")
    def display_student(self, obj):
        return obj.fee_record.student.student_id

    @admin.display(description="Academic Year")
    def display_academic_year(self, obj):
        return obj.fee_record.academic_year_name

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

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            fee_record = (
                FeeRecord.objects
                .select_for_update()
                .get(pk=obj.fee_record_id)
            )

            previous_amount = Decimal("0.00")

            if change:
                previous = (
                    FeePayment.objects
                    .filter(pk=obj.pk)
                    .values("amount", "fee_record_id")
                    .first()
                )

                if previous:
                    previous_amount = previous["amount"]

                    if previous["fee_record_id"] != obj.fee_record_id:
                        raise ValidationError(
                            "An existing payment cannot be moved "
                            "to another student's fee record."
                        )

            available_amount = (
                fee_record.pending_amount + previous_amount
            )

            if obj.amount <= Decimal("0.00"):
                raise ValidationError(
                    "Payment amount must be greater than zero."
                )

            if obj.amount > available_amount:
                raise ValidationError(
                    "Payment exceeds the remaining pending fee."
                )

            # Admin-recorded payments are immediately confirmed.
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


admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)
