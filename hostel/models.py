
from django.contrib.auth.models import User
from django.db import models


HOSTEL_CHOICES = [
    ("Hostel 1", "Hostel 1 - Aravali"),
    ("Hostel 2", "Hostel 2 - Vindhya"),
    ("Hostel 3", "Hostel 3 - Nilgiri"),
    ("Hostel 4", "Hostel 4 - Shivalik"),
    ("Hostel 5", "Hostel 5 - Sahyadri"),
]

HOSTEL_NAMES = {
    "Hostel 1": "Aravali",
    "Hostel 2": "Vindhya",
    "Hostel 3": "Nilgiri",
    "Hostel 4": "Shivalik",
    "Hostel 5": "Sahyadri",
}

FLOOR_CHOICES = [
    (1, "Floor 1"),
    (2, "Floor 2"),
    (3, "Floor 3"),
    (4, "Floor 4"),
]

ROOM_CHOICES = [
    (str(room), str(room))
    for floor in range(1, 5)
    for room in range(floor * 100 + 1, floor * 100 + 26)
]


class HostelRequest(models.Model):

    REQUEST_TYPES = [
        ("Hostel Room", "Hostel Room"),
        ("Food / Mess", "Food / Mess"),
        ("Water Supply", "Water Supply"),
        ("Electricity", "Electricity"),
        ("Hostel Cleanliness", "Hostel Cleanliness"),
        ("Security", "Security"),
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

    hostel_number = models.CharField(
        max_length=20,
        choices=HOSTEL_CHOICES,
        null=True,
        blank=True,
    )

    floor = models.PositiveSmallIntegerField(
        choices=FLOOR_CHOICES,
        null=True,
        blank=True,
    )

    room_number = models.CharField(
        max_length=20,
        choices=ROOM_CHOICES,
    )

    description = models.TextField()

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="Submitted",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def hostel_name(self):
        return HOSTEL_NAMES.get(self.hostel_number, "Not available")

    def __str__(self):
        return f"{self.student.username} - {self.request_type}"
