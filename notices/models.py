from django.contrib.auth.models import User
from django.db import models


class Notice(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField()

    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    created_at = models.DateTimeField(auto_now_add=True)

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.title