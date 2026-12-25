
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from attendance.models import StudentAttendanceGenerationTask
from attendance.services import generate_historical_attendance_for_student


class Command(BaseCommand):
    help = "Process pending historical attendance generation tasks."

    def handle(self, *args, **options):
        processed = 0
        failed = 0
        attempted_task_ids = set()
        today = timezone.localdate()

        self.stdout.write(
            self.style.NOTICE(
                "Checking pending registration attendance tasks..."
            )
        )

        while True:
            now = timezone.now()
            stale_time = now - timedelta(minutes=30)

            with transaction.atomic():
                queryset = (
                    StudentAttendanceGenerationTask.objects
                    .select_for_update(skip_locked=True)
                    .filter(
                        Q(status="PENDING")
                        | Q(status="FAILED", attempts__lt=5)
                        | Q(
                            status="PROCESSING",
                            started_at__lt=stale_time,
                            attempts__lt=5,
                        )
                    )
                    .exclude(pk__in=attempted_task_ids)
                    .order_by("requested_at")
                )

                task = queryset.first()

                if task is None:
                    break

                task.status = "PROCESSING"
                task.attempts += 1
                task.started_at = now
                task.last_error = ""
                task.save(
                    update_fields=[
                        "status",
                        "attempts",
                        "started_at",
                        "last_error",
                        "updated_at",
                    ]
                )

                task_id = task.pk
                student_id = task.student_id
                attempted_task_ids.add(task_id)

            try:
                student = task.student

                result = generate_historical_attendance_for_student(
                    student,
                    today=today,
                )

                StudentAttendanceGenerationTask.objects.filter(
                    pk=task_id,
                    status="PROCESSING",
                ).update(
                    status="COMPLETED",
                    completed_at=timezone.now(),
                    last_error="",
                )

                processed += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Completed attendance for "
                        f"{student.student_id}: {result}"
                    )
                )

            except Exception as error:
                error_message = repr(error)

                StudentAttendanceGenerationTask.objects.filter(
                    pk=task_id,
                    status="PROCESSING",
                ).update(
                    status="FAILED",
                    last_error=error_message,
                )

                failed += 1

                self.stderr.write(
                    self.style.ERROR(
                        f"Attendance generation failed for "
                        f"student ID {student_id}: {error_message}"
                    )
                )

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Attendance queue finished. "
                f"Completed: {processed}, Failed: {failed}"
            )
        )
