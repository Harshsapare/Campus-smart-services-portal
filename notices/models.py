
from django.contrib.auth.models import User
from django.db import models
from django.core.exceptions import ValidationError

from accounts.models import DEPARTMENT_CHOICES


AUDIENCE_CHOICES = [
    ("ALL", "All Departments"),
    ("DEPARTMENT", "Own Department Only"),
]


class Notice(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField()

    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_notices",
    )

    # Who can see this notice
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
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.title

    def clean(self):
        if self.audience == "DEPARTMENT" and not self.department:
            raise ValidationError({
                "department": "A department is required for department-specific notices."
            })

        if self.audience == "ALL":
            self.department = None

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Notice"
        verbose_name_plural = "Notices"
