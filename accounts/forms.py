
import re
from decimal import Decimal

from django import forms
from django.contrib.auth.models import User

from .models import (
    StudentProfile,
    FeeRecord,
    FeePayment,
    DEPARTMENT_CHOICES,
    YEAR_CHOICES,
)


class RegistrationForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)
    department = forms.ChoiceField(choices=DEPARTMENT_CHOICES)
    year = forms.ChoiceField(choices=YEAR_CHOICES)
    phone = forms.CharField(max_length=10, min_length=10)

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()

        if not re.fullmatch(r"[6-9]\d{9}", phone):
            raise forms.ValidationError(
                "Enter a valid 10-digit Indian mobile number."
            )

        if StudentProfile.objects.filter(phone=phone).exists():
            raise forms.ValidationError(
                "This mobile number is already registered."
            )

        return phone

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This email address is already registered."
            )

        return email

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password and confirm_password and password != confirm_password:
            self.add_error(
                "confirm_password",
                "Passwords do not match."
            )

        return cleaned_data


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["phone", "profile_image"]

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()

        if not re.fullmatch(r"[6-9]\d{9}", phone):
            raise forms.ValidationError(
                "Enter a valid 10-digit Indian mobile number."
            )

        duplicate = StudentProfile.objects.filter(
            phone=phone
        ).exclude(pk=self.instance.pk)

        if duplicate.exists():
            raise forms.ValidationError(
                "This mobile number is already registered."
            )

        return phone


class FeeRecordForm(forms.ModelForm):
    class Meta:
        model = FeeRecord
        fields = ["student", "total_fee", "due_date"]
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "total_fee": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
        }

    def clean_total_fee(self):
        total_fee = self.cleaned_data["total_fee"]

        if total_fee <= Decimal("0.00"):
            raise forms.ValidationError(
                "Total fee must be greater than zero."
            )

        if self.instance.pk:
            if total_fee < self.instance.paid_amount:
                raise forms.ValidationError(
                    "Total fee cannot be less than the amount already paid."
                )

        return total_fee


class FeePaymentForm(forms.ModelForm):
    class Meta:
        model = FeePayment
        fields = [
            "fee_record",
            "amount",
            "payment_date",
            "reference",
            "notes",
        ]
        widgets = {
            "amount": forms.NumberInput(
                attrs={"min": "0.01", "step": "0.01"}
            ),
            "payment_date": forms.DateInput(
                attrs={"type": "date"}
            ),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]

        if amount <= Decimal("0.00"):
            raise forms.ValidationError(
                "Payment amount must be greater than zero."
            )

        fee_record = self.cleaned_data.get("fee_record")

        if fee_record:
            remaining = fee_record.pending_amount

            if amount > remaining:
                raise forms.ValidationError(
                    f"Payment exceeds the pending amount of ₹{remaining}."
                )

        return amount
