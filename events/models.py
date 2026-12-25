
from django.contrib.auth.models import User
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.models import DEPARTMENT_CHOICES


AUDIENCE_CHOICES = [
    ("ALL", "All Departments"),
    ("DEPARTMENT", "Own Department Only"),
]


CAMPUS_LOCATION_CHOICES = [
    ("Main Auditorium", "Main Auditorium"),
    ("Seminar Hall", "Seminar Hall"),
    ("Conference Hall", "Conference Hall"),
    ("Open Auditorium", "Open Auditorium"),
    ("Central Library", "Central Library"),
    ("Computer Lab", "Computer Lab"),
    ("Science Block", "Science Block"),
    ("Engineering Block", "Engineering Block"),
    ("Administrative Block", "Administrative Block"),
    ("Sports Ground", "Sports Ground"),
    ("Indoor Stadium", "Indoor Stadium"),
    ("College Canteen", "College Canteen"),
    ("College Entrance", "College Entrance"),
    ("Parking Area", "Parking Area"),
]


class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()

    location = models.CharField(
        max_length=200,
        choices=CAMPUS_LOCATION_CHOICES
    )

    event_date = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=100)

    # Who created this event
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_events"
    )

    # Who can see this event
    audience = models.CharField(
        max_length=15,
        choices=AUDIENCE_CHOICES,
        default="ALL"
    )

    department = models.CharField(
        max_length=10,
        choices=DEPARTMENT_CHOICES,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    @property
    def registered_count(self):
        return self.registrations.count()

    @property
    def available_seats(self):
        return max(0, self.capacity - self.registered_count)

    @property
    def is_full(self):
        return self.registered_count >= self.capacity

    @property
    def is_past(self):
        return self.event_date < timezone.now()

    def clean(self):
        if self.audience == "DEPARTMENT" and not self.department:
            raise ValidationError({
                "department": "A department is required for department-specific events."
            })

        if self.audience == "ALL":
            self.department = None


class EventRegistration(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="registrations"
    )

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="event_registrations"
    )

    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "student"],
                name="unique_event_student_registration"
            )
        ]

    def clean(self):
        if self.event_id and self.event.is_past:
            raise ValidationError(
                "Registration for past events is not allowed."
            )

        if self.event_id and not self.pk:
            if self.event.registrations.count() >= self.event.capacity:
                raise ValidationError(
                    "This event is already full."
                )

    def __str__(self):
        return f"{self.student.username} - {self.event.title}"
