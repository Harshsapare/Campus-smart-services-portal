from django.contrib.auth.models import User
from django.db import models


class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=200)

    event_date = models.DateTimeField()

    capacity = models.PositiveIntegerField(default=100)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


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
        unique_together = ("event", "student")

    def __str__(self):
        return f"{self.student.username} - {self.event.title}"