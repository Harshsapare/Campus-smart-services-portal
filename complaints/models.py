
from django.contrib.auth.models import User
from django.db import models


class Complaint(models.Model):

    CATEGORY_CHOICES = [
        ("Electrical", "Electrical"),
        ("Water", "Water"),
        ("Hostel", "Hostel"),
        ("Classroom", "Classroom"),
        ("Laboratory", "Laboratory"),
        ("Other", "Other"),
    ]

    STATUS_CHOICES = [
        ("Submitted", "Submitted"),
        ("In Progress", "In Progress"),
        ("Resolved", "Resolved"),
        ("Rejected", "Rejected"),
    ]

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="complaints",
    )

    title = models.CharField(max_length=200)

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
    )

    description = models.TextField()
    location = models.CharField(max_length=200)

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="Submitted",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.student.username}"
