
from django.conf import settings
from django.db import models


class Notification(models.Model):

    CATEGORY_CHOICES = [
        ("MARKS", "My Marks"),
        ("COMPLAINT", "Complaints"),
        ("HOSTEL", "Hostel Requests"),
        ("FEES", "Fee Details"),
        ("TIMETABLE", "Timetable"),
        ("PROMOTION", "Semester Promotion"),
        ("ACADEMIC_YEAR", "Academic Year"),
        ("FOOD", "Food Orders"),
        ("EVENT", "Campus Events"),
        ("NOTICE", "Campus Notices"),
        ("ATTENDANCE", "Attendance"),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
    )

    title = models.CharField(max_length=200)

    message = models.TextField()

    target_url = models.CharField(
        max_length=500,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    acknowledged_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient", "acknowledged_at", "created_at"],
            ),
        ]

    def __str__(self):
        return f"{self.title} - {self.recipient.username}"

    @property
    def is_acknowledged(self):
        return self.acknowledged_at is not None
