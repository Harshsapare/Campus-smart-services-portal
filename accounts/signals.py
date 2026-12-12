from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import StudentProfile

User = get_user_model()


@receiver(post_delete, sender=StudentProfile)
def delete_orphaned_student_user(sender, instance, using, **kwargs):
    user_id = instance.user_id

    if not user_id:
        return

    def cleanup():
        User.objects.using(using).filter(
            pk=user_id,
            is_superuser=False
        ).delete()

    transaction.on_commit(cleanup, using=using)