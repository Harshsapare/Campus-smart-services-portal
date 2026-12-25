
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import StudentProfile
from academics.models import Timetable


def is_student_eligible_for_semester(student, calendar):
    """
    Check whether a student belongs to the academic cohort
    associated with this semester calendar.
    """
    try:
        calendar_start_year = int(
            calendar.academic_year.split("-")[0]
        )
    except (ValueError, AttributeError):
        return False

    expected_start_year = (
        student.admission_year
        + ((calendar.semester - 1) // 2)
    )

    return calendar_start_year == expected_start_year


class SemesterCalendar(models.Model):
    SEMESTER_CHOICES = [
        (1, "Semester 1"),
        (2, "Semester 2"),
        (3, "Semester 3"),
        (4, "Semester 4"),
        (5, "Semester 5"),
        (6, "Semester 6"),
        (7, "Semester 7"),
        (8, "Semester 8"),
    ]

    semester = models.PositiveSmallIntegerField(
        choices=SEMESTER_CHOICES
    )

    academic_year = models.CharField(
        max_length=9,
        help_text="Example: 2026-2027"
    )

    start_date = models.DateField()
    end_date = models.DateField()

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["semester", "academic_year"],
                name="unique_attendance_semester_calendar",
            )
        ]

    def clean(self):
        if self.start_date and self.end_date:
            if self.start_date > self.end_date:
                raise ValidationError(
                    "Semester end date cannot be before start date."
                )

    def __str__(self):
        return f"Semester {self.semester} - {self.academic_year}"


# --------------------------------------------------
# STUDENT SEMESTER ATTENDANCE TARGET
# --------------------------------------------------

class AttendanceTarget(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="attendance_targets",
    )

    calendar = models.ForeignKey(
        SemesterCalendar,
        on_delete=models.CASCADE,
        related_name="student_targets",
    )

    target_percentage = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(75),
            MaxValueValidator(100),
        ],
        help_text=(
            "Permanent automatic attendance target "
            "for this student's semester."
        ),
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [
            "student__student_id",
            "calendar__semester",
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "calendar"],
                name="unique_student_semester_attendance_target",
            )
        ]

    def clean(self):
        super().clean()

        if self.student_id and self.calendar_id:

            if not is_student_eligible_for_semester(
                self.student,
                self.calendar,
            ):
                raise ValidationError(
                    "This attendance target does not match "
                    "the student's academic progression."
                )

            if not hasattr(self.student, "academic_record"):
                raise ValidationError(
                    "Student academic record is missing."
                )

            if (
                self.calendar.semester
                > self.student.academic_record.current_semester
            ):
                raise ValidationError(
                    "An attendance target cannot be created "
                    "for a future semester."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.student.student_id} - "
            f"Semester {self.calendar.semester} - "
            f"Target {self.target_percentage}%"
        )


# --------------------------------------------------
# ATTENDANCE SESSION
# --------------------------------------------------

class AttendanceSession(models.Model):
    STATUS_CHOICES = [
        ("SCHEDULED", "Scheduled"),
        ("CONDUCTED", "Conducted"),
        ("CANCELLED", "Cancelled"),
    ]

    calendar = models.ForeignKey(
        SemesterCalendar,
        on_delete=models.CASCADE,
        related_name="sessions",
    )

    timetable = models.ForeignKey(
        Timetable,
        on_delete=models.PROTECT,
        related_name="attendance_sessions",
    )

    session_date = models.DateField()

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="SCHEDULED",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-session_date", "timetable__period"]
        constraints = [
            models.UniqueConstraint(
                fields=["timetable", "session_date"],
                name="unique_timetable_attendance_session",
            )
        ]
        indexes = [
            models.Index(fields=["session_date", "status"]),
        ]

    def clean(self):
        if self.timetable_id and self.calendar_id:
            timetable_type = self.timetable.timetable_type
            semester = self.calendar.semester

            # Semester 8: Project and Internship only.
            if semester == 8:
                if timetable_type not in ("PROJECT", "INTERNSHIP"):
                    raise ValidationError(
                        "Semester 8 attendance is allowed only for "
                        "Project Work and Internship activities."
                    )

            # Semesters 1–7: Regular classes only.
            else:
                if timetable_type != "CLASS":
                    raise ValidationError(
                        "Only regular class attendance is allowed "
                        "for semesters 1 to 7."
                    )

            if self.timetable.semester != semester:
                raise ValidationError(
                    "Timetable semester does not match the calendar."
                )

            if (
                self.timetable.department
                != self.timetable.subject.department
            ):
                raise ValidationError(
                    "Timetable and subject departments do not match."
                )

        if self.session_date and self.calendar_id:
            if not (
                self.calendar.start_date
                <= self.session_date
                <= self.calendar.end_date
            ):
                raise ValidationError(
                    "Session date must be within the semester dates."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.timetable.department} - "
            f"{self.timetable.subject.subject_code} - "
            f"{self.session_date}"
        )


# --------------------------------------------------
# ATTENDANCE RECORD
# --------------------------------------------------

class AttendanceRecord(models.Model):

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PRESENT", "Present"),
        ("ABSENT", "Absent"),
    ]

    SOURCE_CHOICES = [
        ("STAFF", "Staff Marked"),
        ("AUTO", "Automatically Generated"),
    ]

    session = models.ForeignKey(
        AttendanceSession,
        on_delete=models.CASCADE,
        related_name="records",
    )

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default="PENDING",
    )

    # Identifies whether attendance was entered manually or generated.
    # Existing records default to STAFF to protect historical data.
    source = models.CharField(
        max_length=10,
        choices=SOURCE_CHOICES,
        default="STAFF",
        db_index=True,
    )

    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marked_attendance_records",
    )

    marked_at = models.DateTimeField(
        default=timezone.now,
    )

    class Meta:
        ordering = ["student__student_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "student"],
                name="unique_student_session_attendance",
            )
        ]

    def clean(self):

        if self.session_id and self.student_id:

            timetable = self.session.timetable
            calendar = self.session.calendar

            # Student department must match the timetable.
            if self.student.department != timetable.department:
                raise ValidationError(
                    "Student department does not match the class."
                )

            # Student must have an academic record.
            if not hasattr(self.student, "academic_record"):
                raise ValidationError(
                    "Student academic record is missing."
                )

            current_semester = (
                self.student.academic_record.current_semester
            )

            # Do not allow future-semester attendance.
            if calendar.semester > current_semester:
                raise ValidationError(
                    "Student has not reached this semester yet."
                )

            # Allow historical semesters belonging to the
            # student's admission-year academic progression.
            if not is_student_eligible_for_semester(
                self.student,
                calendar,
            ):
                raise ValidationError(
                    "This semester does not match the student's "
                    "admission-year academic progression."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.student.student_id} - "
            f"{self.session.session_date} - {self.status}"
        )


# --------------------------------------------------
# CUSTOM DJANGO ADMIN SIDEBAR ENTRIES
# --------------------------------------------------

class AttendanceRecordsLink(AttendanceRecord):
    class Meta:
        proxy = True
        verbose_name = "Attendance Records"
        verbose_name_plural = "Attendance Records"


class ManageAttendanceLink(AttendanceRecord):
    class Meta:
        proxy = True
        verbose_name = "Manage Attendance"
        verbose_name_plural = "Manage Attendance"



# --------------------------------------------------
# STUDENT HISTORICAL ATTENDANCE GENERATION QUEUE
# --------------------------------------------------

class StudentAttendanceGenerationTask(models.Model):

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PROCESSING", "Processing"),
        ("COMPLETED", "Completed"),
        ("FAILED", "Failed"),
    ]

    student = models.OneToOneField(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="attendance_generation_task",
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="PENDING",
        db_index=True,
    )

    attempts = models.PositiveIntegerField(default=0)

    last_error = models.TextField(
        blank=True,
        default="",
    )

    requested_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["requested_at"]

    def __str__(self):
        return (
            f"{self.student.student_id} - "
            f"Attendance Generation - {self.status}"
        )
