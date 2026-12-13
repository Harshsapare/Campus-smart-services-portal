from decimal import Decimal, ROUND_HALF_UP

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError

from accounts.models import StudentProfile


# --------------------------------------------------
# STUDENT ACADEMIC RECORD
# --------------------------------------------------

class StudentAcademicRecord(models.Model):
    student = models.OneToOneField(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="academic_record"
    )
    current_semester = models.PositiveSmallIntegerField(
        default=1,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(8)
        ]
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.student.student_id} - Semester {self.current_semester}"

    @property
    def current_year(self):
        if self.current_semester <= 2:
            return 1
        if self.current_semester <= 4:
            return 2
        if self.current_semester <= 6:
            return 3
        return 4

    def _get_selected_subjects(self, semester):
        subjects = Subject.objects.filter(
            department=self.student.department,
            regulation="R23",
            semester=semester,
            is_active=True,
            credits__gt=0
        ).order_by("subject_code")

        marks_by_subject = {
            mark.subject_id: mark
            for mark in StudentMark.objects.filter(
                student=self.student,
                semester=semester
            ).select_related("subject")
        }

        compulsory_subjects = []
        elective_groups = {}

        for subject in subjects:
            if subject.elective_group:
                elective_groups.setdefault(
                    subject.elective_group, []
                ).append(subject)
            else:
                compulsory_subjects.append(subject)

        selected_subjects = list(compulsory_subjects)

        for group_subjects in elective_groups.values():
            selected_elective = next(
                (
                    subject for subject in group_subjects
                    if subject.id in marks_by_subject
                ),
                group_subjects[0]
            )
            selected_subjects.append(selected_elective)

        return selected_subjects, marks_by_subject

    def get_semester_summary(self, semester):
        selected_subjects, marks_by_subject = (
            self._get_selected_subjects(semester)
        )

        total_credits = sum(
            (subject.credits for subject in selected_subjects),
            Decimal("0")
        )

        completed_credits = Decimal("0")
        weighted_grade_points = Decimal("0")

        all_results_entered = bool(selected_subjects)
        all_subjects_passed = bool(selected_subjects)

        for subject in selected_subjects:
            mark = marks_by_subject.get(subject.id)

            if not mark or mark.grand_total is None:
                all_results_entered = False
                all_subjects_passed = False
                continue

            if mark.result_status == "Pass":
                completed_credits += subject.credits
                weighted_grade_points += (
                    subject.credits * Decimal(mark.grade_point)
                )
            else:
                all_subjects_passed = False

        sgpa = None

        if (
            all_results_entered
            and all_subjects_passed
            and total_credits > 0
        ):
            sgpa = (
                weighted_grade_points / total_credits
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        return {
            "semester": semester,
            "total_credits": total_credits,
            "completed_credits": completed_credits,
            "sgpa": sgpa,
            "is_completed": all_results_entered,
            "is_passed": (
                all_results_entered and all_subjects_passed
            ),
        }

    def get_cgpa_through(self, semester):
        total_weighted_points = Decimal("0")
        total_passed_credits = Decimal("0")
        completed_semesters = []

        for semester_number in range(1, semester + 1):
            summary = self.get_semester_summary(semester_number)

            if not summary["is_passed"]:
                return {
                    "cgpa": None,
                    "total_credits": total_passed_credits,
                    "completed_semesters": completed_semesters,
                }

            selected_subjects, marks_by_subject = (
                self._get_selected_subjects(semester_number)
            )

            for subject in selected_subjects:
                mark = marks_by_subject.get(subject.id)

                if not mark or mark.result_status != "Pass":
                    return {
                        "cgpa": None,
                        "total_credits": total_passed_credits,
                        "completed_semesters": completed_semesters,
                    }

                total_weighted_points += (
                    subject.credits * Decimal(mark.grade_point)
                )

            total_passed_credits += summary["total_credits"]
            completed_semesters.append(semester_number)

        cgpa = None

        if total_passed_credits > 0:
            cgpa = (
                total_weighted_points / total_passed_credits
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        return {
            "cgpa": cgpa,
            "total_credits": total_passed_credits,
            "completed_semesters": completed_semesters,
        }


# --------------------------------------------------
# SEMESTER PROMOTION SETTINGS
# --------------------------------------------------

class SemesterPromotionSettings(models.Model):
    next_promotion_date = models.DateField(
        null=True,
        blank=True
    )
    promotion_enabled = models.BooleanField(default=True, editable=False)
    last_run_for = models.DateField(
        null=True,
        blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Semester Promotion Settings"
        verbose_name_plural = "Semester Promotion Settings"

    def __str__(self):
        return "Semester promotion settings"


# --------------------------------------------------
# SEMESTER PROMOTION HISTORY
# --------------------------------------------------

class SemesterPromotionHistory(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="semester_promotion_history"
    )
    from_semester = models.PositiveSmallIntegerField()
    to_semester = models.PositiveSmallIntegerField()
    promoted_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-promoted_on", "-created_at"]

    def __str__(self):
        return (
            f"{self.student.student_id}: "
            f"Semester {self.from_semester} to {self.to_semester}"
        )


# --------------------------------------------------
# SUBJECTS
# --------------------------------------------------

class Subject(models.Model):

    SUBJECT_TYPE_CHOICES = [
        ("THEORY", "Theory"),
        ("LAB", "Laboratory"),
        ("PROJECT", "Project"),
        ("SEMINAR", "Seminar"),
        ("OTHER", "Other"),
    ]

    department = models.CharField(
        max_length=10,
        choices=[
            ("CSE", "Computer Science and Engineering"),
            ("ECE", "Electronics and Communication Engineering"),
            ("EEE", "Electrical and Electronics Engineering"),
            ("CVL", "Civil Engineering"),
            ("MEC", "Mechanical Engineering"),
            ("CHE", "Chemical Engineering"),
        ]
    )

    regulation = models.CharField(
        max_length=10,
        default="R23"
    )

    semester = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(8)
        ]
    )

    subject_code = models.CharField(max_length=20)
    subject_name = models.CharField(max_length=200)

    credits = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        default=0
    )

    subject_type = models.CharField(
        max_length=10,
        choices=SUBJECT_TYPE_CHOICES,
        default="THEORY"
    )

    is_active = models.BooleanField(default=True)

    COURSE_CATEGORY_CHOICES = [
        ("CORE", "Core"),
        ("PE", "Professional Elective"),
        ("OE", "Open Elective"),
        ("SEC", "Skill Enhancement"),
        ("AUDIT", "Audit Course"),
        ("INTERNSHIP", "Internship"),
        ("PROJECT", "Project"),
        ("OTHER", "Other"),
    ]

    course_category = models.CharField(
        max_length=15,
        choices=COURSE_CATEGORY_CHOICES,
        default="CORE",
    )

    elective_group = models.CharField(
        max_length=30,
        blank=True,
        default="",
        help_text="Example: PE-I, PE-II, OE-I. Leave blank for non-electives.",
    )

    source_status = models.CharField(
        max_length=10,
        choices=[
            ("OFFICIAL", "Verified official syllabus"),
            ("MANUAL", "Manually prepared"),
        ],
        default="OFFICIAL",
    )

    class Meta:
        ordering = ["department", "semester", "subject_code"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "department",
                    "regulation",
                    "semester",
                    "subject_code",
                ],
                name="unique_department_semester_subject",
            )
        ]

    def save(self, *args, **kwargs):
        if self.subject_type == "LAB":
            self.credits = Decimal("1.5")
        elif self.course_category in [
            "AUDIT",
            "INTERNSHIP",
            "PROJECT",
            "OTHER",
        ]:
            self.credits = Decimal("0")
        elif self.subject_type == "THEORY":
            self.credits = Decimal("3")
        else:
            self.credits = Decimal("0")

        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"]) | {"credits"}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.subject_code} - {self.subject_name} "
            f"({self.department}, Semester {self.semester})"
        )


# --------------------------------------------------
# STUDENT MARKS
# --------------------------------------------------

class StudentMark(models.Model):

    MARK_SOURCE_CHOICES = [
        ("STAFF", "Entered by Staff"),
        ("AUTO", "Auto-generated Demo Marks"),
    ]

    student = models.ForeignKey(
        "accounts.StudentProfile",
        on_delete=models.CASCADE,
        related_name="academic_marks"
    )

    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.PROTECT,
        related_name="student_marks"
    )

    semester = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(8)
        ]
    )

    internal_test_1 = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(10)
        ]
    )

    internal_test_2 = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(10)
        ]
    )

    assignments = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(10)
        ]
    )

    semester_exam_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(70)
        ]
    )

    mark_source = models.CharField(
        max_length=10,
        choices=MARK_SOURCE_CHOICES,
        default="STAFF"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["semester", "subject__subject_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "subject", "semester"],
                name="unique_student_subject_semester_mark"
            )
        ]

    def clean(self):
        super().clean()

        if self.subject_id and self.student_id:
            if self.subject.department != self.student.department:
                raise ValidationError(
                    "The subject must belong to the student's department."
                )

            if self.subject.semester != self.semester:
                raise ValidationError(
                    "The subject semester must match the marks semester."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def internal_total(self):
        entered_marks = [
            value
            for value in [
                self.internal_test_1,
                self.internal_test_2,
                self.assignments,
            ]
            if value is not None
        ]

        if len(entered_marks) != 3:
            return None

        return sum(entered_marks, Decimal("0"))

    @property
    def grand_total(self):
        internal_fields = [
            self.internal_test_1,
            self.internal_test_2,
            self.assignments,
        ]

        if any(value is None for value in internal_fields):
            return None

        if self.semester_exam_marks is None:
            return None

        internal_total = sum(
            internal_fields,
            Decimal("0")
        )

        return internal_total + self.semester_exam_marks

    @property
    def grade(self):
        total = self.grand_total

        if total is None:
            return "Pending"

        if (
            self.semester_exam_marks < Decimal("25")
            or total < Decimal("40")
        ):
            return "F"

        if total >= 90:
            return "S"
        if total >= 80:
            return "A"
        if total >= 70:
            return "B"
        if total >= 60:
            return "C"
        if total >= 50:
            return "D"
        if total >= 40:
            return "E"

        return "F"

    @property
    def grade_point(self):
        grade_points = {
            "S": 10,
            "A": 9,
            "B": 8,
            "C": 7,
            "D": 6,
            "E": 5,
            "F": 0,
        }

        return grade_points.get(self.grade, 0)

    @property
    def result_status(self):
        if self.grade == "Pending":
            return "Pending"

        if self.grade == "F":
            return "Fail"

        return "Pass"

    def __str__(self):
        return (
            f"{self.student.student_id} - "
            f"{self.subject.subject_code} - "
            f"Semester {self.semester}"
        )


# --------------------------------------------------
# UNIFIED TIMETABLE
# --------------------------------------------------

class Timetable(models.Model):

    TIMETABLE_TYPE_CHOICES = [
        ("CLASS", "Regular Classes"),
        ("PROJECT", "Project Work"),
        ("INTERNSHIP", "Internship"),
        ("OTHER", "Other Activity"),
    ]

    DAY_CHOICES = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
    ]

    PERIOD_CHOICES = [
        (1, "9:00 AM - 10:00 AM"),
        (2, "10:00 AM - 11:00 AM"),
        (3, "11:00 AM - 12:00 PM"),
        (4, "12:00 PM - 1:00 PM"),
        (5, "2:00 PM - 3:00 PM"),
        (6, "3:00 PM - 4:00 PM"),
    ]

    department = models.CharField(
        max_length=10,
        choices=Subject._meta.get_field("department").choices,
    )

    semester = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(8),
        ]
    )

    timetable_type = models.CharField(
        max_length=15,
        choices=TIMETABLE_TYPE_CHOICES,
        default="CLASS",
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="timetable_items",
    )

    day = models.PositiveSmallIntegerField(
        choices=DAY_CHOICES,
    )

    period = models.PositiveSmallIntegerField(
        choices=PERIOD_CHOICES,
        null=True,
        blank=True,
    )

    start_time = models.TimeField(
        null=True,
        blank=True,
    )

    end_time = models.TimeField(
        null=True,
        blank=True,
    )

    title = models.CharField(
        max_length=200,
        blank=True,
    )

    description = models.TextField(blank=True)

    class Meta:
        ordering = [
            "department",
            "semester",
            "day",
            "period",
            "start_time",
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "department",
                    "semester",
                    "day",
                    "period",
                ],
                condition=models.Q(
                    timetable_type="CLASS",
                    period__isnull=False,
                ),
                name="unique_timetable_class_period",
            )
        ]

    def clean(self):
        super().clean()

        if self.subject_id:
            if (
                self.subject.department != self.department
                or self.subject.semester != self.semester
            ):
                raise ValidationError(
                    "The selected subject must belong to the same "
                    "department and semester."
                )

            if self.subject.regulation != "R23":
                raise ValidationError(
                    "Only R23 subjects can be used in the timetable."
                )

            if not self.subject.is_active:
                raise ValidationError(
                    "Inactive subjects cannot be used in the timetable."
                )

        if self.timetable_type == "CLASS":
            if self.semester == 8:
                raise ValidationError(
                    "Semester 8 uses project and internship activities, "
                    "not regular class periods."
                )

            if self.period is None:
                raise ValidationError(
                    "A period is required for regular classes."
                )

            if self.subject.credits <= 0:
                raise ValidationError(
                    "Zero-credit subjects cannot be used for regular classes."
                )

            if self.subject.course_category in [
                "PROJECT",
                "INTERNSHIP",
            ]:
                raise ValidationError(
                    "Project and internship subjects must be entered "
                    "as activities."
                )

        else:
            if self.period is not None:
                raise ValidationError(
                    "Activities should not use a regular class period."
                )

            if self.timetable_type == "PROJECT":
                if self.subject.course_category != "PROJECT":
                    raise ValidationError(
                        "Select a project subject for project activities."
                    )

            elif self.timetable_type == "INTERNSHIP":
                if self.subject.course_category != "INTERNSHIP":
                    raise ValidationError(
                        "Select an internship subject for internship activities."
                    )

        if (
            self.start_time
            and self.end_time
            and self.end_time <= self.start_time
        ):
            raise ValidationError(
                "End time must be later than start time."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.department} - Semester {self.semester} - "
            f"{self.get_day_display()} - "
            f"{self.title or self.subject.subject_name}"
        )