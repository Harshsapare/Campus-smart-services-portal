
from django.contrib.auth.models import User
from django.db import models


class HostelRequest(models.Model):

    REQUEST_TYPES = [
        ("Room Change", "Room Change"),
        ("Maintenance", "Maintenance"),
        ("Water", "Water"),
        ("Electrical", "Electrical"),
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
        related_name="hostel_requests",
    )

    request_type = models.CharField(
        max_length=50,
        choices=REQUEST_TYPES,
    )

    room_number = models.CharField(max_length=20)

    description = models.TextField()

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="Submitted",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.student.username} - {self.request_type}"
