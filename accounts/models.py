
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone


DEPARTMENT_CHOICES = [
    ("CSE", "Computer Science and Engineering"),
    ("ECE", "Electronics and Communication Engineering"),
    ("EEE", "Electrical and Electronics Engineering"),
    ("CVL", "Civil Engineering"),
    ("MEC", "Mechanical Engineering"),
    ("CHE", "Chemical Engineering"),
]

YEAR_CHOICES = [
    (1, "First Year"),
    (2, "Second Year"),
    (3, "Third Year"),
    (4, "Fourth Year"),
]

ANNUAL_FEE = Decimal("200000.00")

PAYMENT_METHOD_CHOICES = [
    ("ONLINE_DEMO", "Online (Demo)"),
    ("CASH", "Cash (Management)"),
]

PAYMENT_STATUS_CHOICES = [
    ("PENDING", "Awaiting Admin Confirmation"),
    ("CONFIRMED", "Confirmed"),
]


class StudentProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="student_profile"
    )

    student_id = models.CharField(max_length=20, unique=True)
    department = models.CharField(max_length=10, choices=DEPARTMENT_CHOICES)
    admission_year = models.PositiveIntegerField(default=2026)
    year = models.PositiveIntegerField(choices=YEAR_CHOICES, default=1)
    phone = models.CharField(max_length=10)

    profile_image = models.ImageField(
        upload_to="profiles/",
        blank=True,
        null=True
    )

    promotion_hold = models.BooleanField(default=False)
    graduated = models.BooleanField(default=False)
    discontinued = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.student_id}"

    @property
    def academic_year_name(self):
        return dict(YEAR_CHOICES).get(self.year, "Unknown")


class HotelManagerProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="hotel_manager_profile"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Hotel Manager - {self.user.username}"


class FeeRecord(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="fee_records"
    )

    academic_year = models.PositiveIntegerField(choices=YEAR_CHOICES)

    total_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=ANNUAL_FEE
    )

    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student", "academic_year"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "academic_year"],
                name="unique_student_academic_fee"
            )
        ]

    def __str__(self):
        return f"{self.student.student_id} - Year {self.academic_year} Fees"

    @property
    def academic_year_name(self):
        return dict(YEAR_CHOICES).get(self.academic_year, "Unknown")

    @property
    def paid_amount(self):
        return (
            self.payments.filter(status="CONFIRMED").aggregate(
                total=Sum("amount")
            )["total"]
            or Decimal("0.00")
        )

    @property
    def pending_amount(self):
        return max(
            self.total_fee - self.paid_amount,
            Decimal("0.00")
        )

    @property
    def payment_status(self):
        if self.total_fee <= 0:
            return "Not Assigned"
        if self.pending_amount <= 0:
            return "Paid"
        if self.paid_amount > 0:
            return "Partially Paid"
        return "Pending"

    def clean(self):
        super().clean()

        if self.academic_year not in dict(YEAR_CHOICES):
            raise ValidationError({
                "academic_year": "Invalid academic year."
            })

        if self.total_fee < 0:
            raise ValidationError({
                "total_fee": "Total fee cannot be negative."
            })

        if self.pk and self.total_fee < self.paid_amount:
            raise ValidationError({
                "total_fee": (
                    "Total fee cannot be less than "
                    "the amount already confirmed as paid."
                )
            })


class FeePayment(models.Model):
    fee_record = models.ForeignKey(
        FeeRecord,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default="CASH"
    )

    status = models.CharField(
        max_length=10,
        choices=PAYMENT_STATUS_CHOICES,
        default="CONFIRMED"
    )

    payment_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"₹{self.amount} - "
            f"{self.fee_record.student.student_id}"
        )

    def clean(self):
        super().clean()

        if self.amount <= 0:
            raise ValidationError({
                "amount": "Payment must be greater than zero."
            })

        if not self.fee_record_id:
            return

        existing_payments = FeePayment.objects.filter(
            fee_record_id=self.fee_record_id
        )

        if self.pk:
            existing_payments = existing_payments.exclude(pk=self.pk)

        already_recorded = (
            existing_payments.aggregate(
                total=Sum("amount")
            )["total"]
            or Decimal("0.00")
        )

        if already_recorded + self.amount > self.fee_record.total_fee:
            raise ValidationError({
                "amount": (
                    "This payment exceeds the remaining fee "
                    "available for this academic year."
                )
            })


class StudentFeeOverview(StudentProfile):
    class Meta:
        proxy = True
        verbose_name = "Fee Record"
        verbose_name_plural = "Fee Records"
