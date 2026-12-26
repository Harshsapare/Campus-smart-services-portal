
from datetime import timedelta
from time import monotonic

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from academics.services import generate_previous_semester_marks_for_student
from attendance.models import StudentAttendanceGenerationTask
from attendance.services import generate_historical_attendance_for_student


class Command(BaseCommand):
    help = "Process pending registration marks and attendance tasks."

    def log(self, message, style=None):
        timestamp = timezone.localtime().strftime("%H:%M:%S")
        output = f"[{timestamp}] {message}"

        if style:
            self.stdout.write(style(output))
        else:
            self.stdout.write(output)

        self.stdout.flush()

    def handle(self, *args, **options):
        processed = 0
        failed = 0
        attempted_task_ids = set()
        today = timezone.localdate()

        self.log("Checking pending registration tasks...")

        while True:
            now = timezone.now()
            stale_time = now - timedelta(hours=7)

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
                total_start = monotonic()

                self.log(
                    f"Starting task {task_id}, "
                    f"student profile ID {student_id}"
                )

                student = task.student

                stage_start = monotonic()
                self.log("Starting previous-semester marks generation...")

                marks_result = generate_previous_semester_marks_for_student(
                    student
                )

                self.log(
                    f"Marks generation finished in "
                    f"{monotonic() - stage_start:.2f} seconds: "
                    f"{marks_result}"
                )

                stage_start = monotonic()
                self.log("Starting historical attendance generation...")

                attendance_result = generate_historical_attendance_for_student(
                    student,
                    today=today,
                )

                self.log(
                    f"Attendance generation finished in "
                    f"{monotonic() - stage_start:.2f} seconds: "
                    f"{attendance_result}"
                )

                marks_errors = marks_result.get("errors", [])
                if marks_errors:
                    raise RuntimeError(
                        "Previous-semester marks generation errors: "
                        f"{marks_errors}"
                    )

                self.log("Updating task status to COMPLETED...")

                StudentAttendanceGenerationTask.objects.filter(
                    pk=task_id,
                    status="PROCESSING",
                ).update(
                    status="COMPLETED",
                    completed_at=timezone.now(),
                    last_error="",
                )

                processed += 1

                self.log(
                    f"Task {task_id} completed in "
                    f"{monotonic() - total_start:.2f} seconds.",
                    self.style.SUCCESS,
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

                self.log(
                    f"Task {task_id} failed: {error_message}",
                    self.style.ERROR,
                )

        self.log("")
        self.log(
            f"Registration queue finished. "
            f"Completed: {processed}, Failed: {failed}",
            self.style.SUCCESS,
        )
