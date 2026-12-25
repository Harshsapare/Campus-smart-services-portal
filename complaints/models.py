
from django.contrib.auth.models import User
from django.db import models


class Complaint(models.Model):

    CATEGORY_CHOICES = [
        ("ACADEMIC", "Academic Issues"),
        ("ADMINISTRATION", "Administration"),
        ("CAMPUS", "Campus Facilities"),
        ("TRANSPORT", "Transport"),
        ("OTHER", "Other Services"),
    ]

    STATUS_CHOICES = [
        ("Submitted", "Submitted"),
        ("In Progress", "In Progress"),
        ("Resolved", "Resolved"),
        ("Rejected", "Rejected"),
    ]

    DESTINATION_CHOICES = [
        ("DEPARTMENT", "Department"),
        ("MANAGEMENT", "Management"),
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

    issue = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    description = models.TextField()
    location = models.CharField(max_length=200)

    destination = models.CharField(
        max_length=20,
        choices=DESTINATION_CHOICES,
        default="DEPARTMENT",
    )

    department = models.CharField(
        max_length=10,
        blank=True,
        default="",
    )

    response = models.TextField(
        blank=True,
        default="",
    )

    responded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="handled_complaints",
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="Submitted",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.student.username}"


class ManagementComplaint(Complaint):

    class Meta:
        proxy = True
        verbose_name = "Management Complaint"
        verbose_name_plural = "Management Complaints"


class DepartmentComplaint(Complaint):

    class Meta:
        proxy = True
        verbose_name = "Department Complaint"
        verbose_name_plural = "Department Complaints"
