
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction

User = get_user_model()


class Command(BaseCommand):
    help = "Find and optionally delete orphaned student and staff accounts."

    def add_arguments(self, parser):
        parser.add_argument(
            "--delete",
            action="store_true",
            help="Permanently delete the listed orphaned accounts."
        )

    def handle(self, *args, **options):
        orphaned_users = []

        users = User.objects.filter(is_superuser=False)

        for user in users:
            has_student = hasattr(user, "student_profile")
            has_staff = hasattr(user, "staff_profile")
            has_hotel_manager = hasattr(user, "hotel_manager_profile")

            if not has_student and not has_staff and not has_hotel_manager:
                orphaned_users.append(user)

        if not orphaned_users:
            self.stdout.write(
                self.style.SUCCESS("No orphaned accounts found.")
            )
            return

        self.stdout.write(
            self.style.WARNING(
                f"Found {len(orphaned_users)} orphaned account(s):"
            )
        )

        for user in orphaned_users:
            self.stdout.write(
                f"ID: {user.id} | "
                f"Username: {user.username} | "
                f"Email: {user.email} | "
                f"Staff status: {user.is_staff}"
            )

        if not options["delete"]:
            self.stdout.write(
                self.style.WARNING(
                    "Nothing deleted. Review the list, then use --delete "
                    "to permanently delete these accounts."
                )
            )
            return

        with transaction.atomic():
            for user in orphaned_users:
                user.delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully deleted {len(orphaned_users)} orphaned account(s)."
            )
        )
