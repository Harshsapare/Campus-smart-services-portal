
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models, transaction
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

PREVIOUS_YEAR_REFERENCE = "SYSTEM_PREVIOUS_YEAR_CREDIT"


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

    graduated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.student_id}"

    @property
    def academic_year_name(self):
        return dict(YEAR_CHOICES).get(self.year, "Unknown")

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)

            # Create fee records only for current and future academic years.
            # Historical payments are handled separately during registration.
            for academic_year in range(self.year, 5):
                FeeRecord.objects.get_or_create(
                    student=self,
                    academic_year=academic_year,
                    defaults={
                        "total_fee": ANNUAL_FEE
                    }
                )


class HotelManagerProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="hotel_manager_profile"
    )

    phone = models.CharField(
        max_length=10,
        blank=True,
        default=""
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

        if self.amount is None or self.amount <= 0:
            raise ValidationError({
                "amount": "Payment must be greater than zero."
            })

        if not self.fee_record_id:
            return

        # Pending payments do not reduce the confirmed fee balance.
        # Only confirmed payments count towards the annual fee limit.
        if self.status == "CONFIRMED":
            existing_payments = FeePayment.objects.filter(
                fee_record_id=self.fee_record_id,
                status="CONFIRMED"
            )

            if self.pk:
                existing_payments = existing_payments.exclude(
                    pk=self.pk
                )

            already_confirmed = (
                existing_payments.aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            )

            if already_confirmed + self.amount > self.fee_record.total_fee:
                remaining = max(
                    self.fee_record.total_fee - already_confirmed,
                    Decimal("0.00")
                )

                raise ValidationError({
                    "amount": (
                        f"Cannot confirm this payment. "
                        f"Only ₹{remaining:.2f} remains available "
                        f"for this academic year."
                    )
                })

    def save(self, *args, **kwargs):
        # Lock the fee record so simultaneous confirmations
        # cannot exceed the annual fee balance.
        with transaction.atomic():
            locked_fee_record = (
                FeeRecord.objects
                .select_for_update()
                .get(pk=self.fee_record_id)
            )

            self.fee_record = locked_fee_record

            # Validate every normal save, including admin confirmation.
            self.full_clean()

            super().save(*args, **kwargs)


class StudentFeeOverview(StudentProfile):
    class Meta:
        proxy = True
        verbose_name = "Fee Record"
        verbose_name_plural = "Fee Records"


class StaffProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="staff_profile"
    )

    department = models.CharField(
        max_length=10,
        choices=DEPARTMENT_CHOICES
    )

    phone = models.CharField(
        max_length=10,
        blank=True,
        default=""
    )

    profile_image = models.ImageField(
        upload_to="profiles/staff/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.department}"


class AdminProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="admin_profile"
    )

    phone = models.CharField(
        max_length=10,
        blank=True,
        default=""
    )

    profile_image = models.ImageField(
        upload_to="profiles/admin/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Admin Profile - {self.user.username}"
