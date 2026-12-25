
import random
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.urls import reverse

from accounts.models import FeeRecord, FeePayment, StudentProfile
from accounts.academic import ANNUAL_FEE

from .models import (
    StudentAcademicRecord,
    SemesterPromotionSettings,
    SemesterPromotionHistory,
    Subject,
    StudentMark,
)


# --------------------------------------------------
# UPDATE SUBJECT CREDITS
# --------------------------------------------------

def update_subject_credits():
    """Apply the portal's credit rules to existing subjects."""

    zero_credit_categories = [
        "AUDIT",
        "INTERNSHIP",
        "PROJECT",
        "OTHER",
    ]

    Subject.objects.filter(
        Q(course_category__in=zero_credit_categories)
        | ~Q(subject_type__in=["THEORY", "LAB"])
    ).update(credits=Decimal("0"))

    Subject.objects.filter(
        subject_type="THEORY"
    ).exclude(
        course_category__in=zero_credit_categories
    ).update(credits=Decimal("3"))

    Subject.objects.filter(
        subject_type="LAB"
    ).exclude(
        course_category__in=zero_credit_categories
    ).update(credits=Decimal("1.5"))


# --------------------------------------------------
# SELECT SUBJECTS FOR ONE STUDENT
# --------------------------------------------------

def get_student_semester_subjects(student, semester):
    """
    Return compulsory subjects and one subject from each
    elective group.

    Existing elective marks determine the selected elective.
    Otherwise, the first elective is selected.
    """

    subjects = list(
        Subject.objects.filter(
            department=student.department,
            regulation="R23",
            semester=semester,
            is_active=True,
        ).order_by("subject_code")
    )

    existing_marks = {
        mark.subject_id: mark
        for mark in StudentMark.objects.filter(
            student=student,
            semester=semester,
        )
    }

    compulsory_subjects = []
    elective_groups = {}

    for subject in subjects:
        if subject.elective_group:
            elective_groups.setdefault(
                subject.elective_group,
                []
            ).append(subject)
        else:
            compulsory_subjects.append(subject)

    selected_subjects = list(compulsory_subjects)

    for group_subjects in elective_groups.values():
        selected_elective = next(
            (
                subject
                for subject in group_subjects
                if subject.id in existing_marks
            ),
            group_subjects[0]
        )

        selected_subjects.append(selected_elective)

    return selected_subjects


# --------------------------------------------------
# CHECK WHETHER A SUBJECT HAS COMPLETE MARKS
# --------------------------------------------------

def _subject_marks_complete(mark):
    """Check whether every marks component has been entered."""

    return all(
        value is not None
        for value in (
            mark.internal_test_1,
            mark.internal_test_2,
            mark.assignments,
            mark.semester_exam_marks,
        )
    )


# --------------------------------------------------
# GENERATE MISSING MARKS
# --------------------------------------------------

def _set_auto_marks(mark):
    """
    Fill only blank mark components without overwriting
    existing values.

    STAFF records are never modified.
    """

    if mark.mark_source == "STAFF":
        return False

    changed = False

    internal_fields = [
        "internal_test_1",
        "internal_test_2",
        "assignments",
    ]

    for field in internal_fields:
        if getattr(mark, field) is None:
            setattr(
                mark,
                field,
                Decimal(random.randint(7, 10))
            )
            changed = True

    internal_total = sum(
        (getattr(mark, field) for field in internal_fields),
        Decimal("0")
    )

    if mark.semester_exam_marks is None:
        minimum_exam = max(25, 40 - int(internal_total))

        if minimum_exam > 70:
            raise ValueError(
                "Cannot generate passing marks without changing "
                "existing marks. Please review this record."
            )

        mark.semester_exam_marks = Decimal(
            random.randint(minimum_exam, 70)
        )
        changed = True

    if changed:
        mark.full_clean()
        mark.save()

    return changed


# --------------------------------------------------
# CONSOLIDATED SEMESTER MARKS NOTIFICATION
# --------------------------------------------------

def create_semester_marks_notification(student, semester):
    """
    Create one automatic marks notification per student
    per semester.

    Repeated marks generation will not create another
    notification for the same semester.
    """

    from notifications.models import Notification

    title = "Automatic Marks Generated"

    message = (
        f"Your automatically generated marks for Semester "
        f"{semester} are available. You can view all subject-wise "
        f"marks on the marks page."
    )

    already_notified = Notification.objects.filter(
        recipient_id=student.user_id,
        category="MARKS",
        title=title,
        message=message,
    ).exists()

    if already_notified:
        return

    Notification.objects.create(
        recipient_id=student.user_id,
        category="MARKS",
        title=title,
        message=message,
        target_url=reverse("academics:student_marks"),
    )


# --------------------------------------------------
# GENERATE DEMO MARKS FOR ONE STUDENT AND SEMESTER
# --------------------------------------------------

@transaction.atomic
def generate_demo_marks_for_student(student, semester):
    """
    Generate missing AUTO marks for one student and semester.

    STAFF records are completely protected, subject by subject.
    Existing AUTO values are preserved.
    Only missing AUTO components are generated.
    Does not promote students.
    """

    if semester < 1 or semester > 8:
        raise ValueError("Semester must be between 1 and 8.")

    academic_record = (
        StudentAcademicRecord.objects
        .select_for_update()
        .filter(student=student)
        .first()
    )

    if not academic_record:
        raise ValueError(
            "This student does not have an academic record."
        )

    subjects = get_student_semester_subjects(student, semester)

    if not subjects:
        raise ValueError(
            "No active subjects were found for this student's "
            "department and semester."
        )

    created_count = 0
    updated_count = 0
    skipped_staff_count = 0

    for subject in subjects:
        mark, created = StudentMark.objects.get_or_create(
            student=student,
            subject=subject,
            semester=semester,
            defaults={"mark_source": "AUTO"},
        )

        if mark.mark_source == "STAFF":
            skipped_staff_count += 1
            continue

        changed = _set_auto_marks(mark)

        if created and changed:
            created_count += 1
        elif changed:
            updated_count += 1

    # One notification for the entire semester,
    # not one notification for every subject.
    if created_count or updated_count:
        transaction.on_commit(
            lambda: create_semester_marks_notification(
                student,
                semester
            )
        )

    return {
        "student": student.student_id,
        "semester": semester,
        "subjects": len(subjects),
        "created": created_count,
        "updated": updated_count,
        "skipped_staff": skipped_staff_count,
    }


# --------------------------------------------------
# GENERATE PREVIOUS SEMESTER MARKS FOR ONE STUDENT
# --------------------------------------------------

@transaction.atomic
def generate_previous_semester_marks_for_student(student):
    """
    Automatically generate demo marks for all semesters
    before the student's current semester.

    Current-semester marks are never generated.
    STAFF marks are protected.
    Existing AUTO marks are preserved.
    """

    academic_record = StudentAcademicRecord.objects.filter(
        student=student
    ).first()

    if not academic_record:
        raise ValueError(
            "This student does not have an academic record."
        )

    total_created = 0
    total_updated = 0
    total_staff_skipped = 0
    errors = []

    for semester in range(1, academic_record.current_semester):
        try:
            result = generate_demo_marks_for_student(
                student,
                semester
            )

            total_created += result["created"]
            total_updated += result["updated"]
            total_staff_skipped += result["skipped_staff"]

        except Exception as error:
            errors.append(
                f"Semester {semester}: "
                f"{type(error).__name__}: {error}"
            )

    return {
        "created": total_created,
        "updated": total_updated,
        "staff_skipped": total_staff_skipped,
        "errors": errors,
    }


# --------------------------------------------------
# GENERATE AUTOMATIC MARKS FOR A GROUP OF STUDENTS
# --------------------------------------------------


@transaction.atomic
def generate_semester_demo_marks(students, semester):
    """
    Generate missing AUTO marks for a group of students.

    STAFF protection is applied separately to each subject.
    Existing AUTO values are preserved.
    One consolidated notification is created per student
    when marks are generated or updated for the semester.
    """

    students = list(students)

    if not students:
        return {
            "students": 0,
            "subjects": 0,
            "generated": 0,
            "staff_protected": 0,
            "subjects_processed": 0,
        }

    selected_subjects_by_student = {}
    subject_students = {}

    for student in students:
        selected_subjects = get_student_semester_subjects(
            student,
            semester
        )

        selected_subjects_by_student[student.pk] = selected_subjects

        for subject in selected_subjects:
            subject_students.setdefault(
                subject.pk,
                {"subject": subject, "students": []}
            )["students"].append(student)

    generated_count = 0
    staff_protected = 0
    subjects_processed = 0
    students_with_changes = {}

    for subject_data in subject_students.values():
        subject = subject_data["subject"]
        subjects_processed += 1

        for student in subject_data["students"]:
            mark, created = StudentMark.objects.get_or_create(
                student=student,
                subject=subject,
                semester=semester,
                defaults={"mark_source": "AUTO"},
            )

            if mark.mark_source == "STAFF":
                staff_protected += 1
                continue

            if _set_auto_marks(mark):
                generated_count += 1
                students_with_changes[student.pk] = student

    # One consolidated notification per student for this semester.
    for student in students_with_changes.values():
        transaction.on_commit(
            lambda student=student: create_semester_marks_notification(
                student,
                semester
            )
        )

    return {
        "students": len(students),
        "subjects": sum(
            len(subjects)
            for subjects in selected_subjects_by_student.values()
        ),
        "generated": generated_count,
        "staff_protected": staff_protected,
        "subjects_processed": subjects_processed,
    }



# --------------------------------------------------
# GENERATE MISSING MARKS ON SCHEDULED DATES
# --------------------------------------------------

@transaction.atomic
def run_scheduled_marks_generation(
    today=None,
    dry_run=False,
    test_student_id=None,
):
    """
    December 15: Generate missing marks for odd semesters.
    June 30: Generate missing marks for even semesters.

    In dry-run mode, all database changes are rolled back.
    STAFF marks are protected and existing AUTO marks are preserved.
    """

    today = today or timezone.localdate()

    if (today.month, today.day) == (12, 15):
        eligible_semesters = [1, 3, 5, 7]
    elif (today.month, today.day) == (6, 30):
        eligible_semesters = [2, 4, 6, 8]
    else:
        return (
            f"No marks generation today ({today}). "
            "Automatic marks generation is allowed only "
            "on December 15 and June 30."
        )

    total_created = 0
    total_updated = 0
    total_staff_skipped = 0
    total_errors = 0
    error_details = []

    records_query = StudentAcademicRecord.objects.filter(
        student__graduated=False,
        current_semester__in=eligible_semesters,
    )

    if test_student_id:
        records_query = records_query.filter(
            student__student_id=test_student_id
        )

    with transaction.atomic():
        records = list(
            records_query.select_related("student")
        )

        for record in records:
            student = record.student
            semester = record.current_semester

            try:
                result = generate_demo_marks_for_student(
                    student,
                    semester
                )

                total_created += result["created"]
                total_updated += result["updated"]
                total_staff_skipped += result["skipped_staff"]

            except Exception as error:
                total_errors += 1
                error_details.append(
                    f"Student {student.student_id}, "
                    f"Semester {semester}: "
                    f"{type(error).__name__}: {error}"
                )

        message = (
            f"Marks generation for {today}. "
            f"Eligible semesters: {eligible_semesters}. "
            f"Eligible students checked: {len(records)}. "
            f"Created: {total_created}, "
            f"Updated: {total_updated}, "
            f"Staff records protected: {total_staff_skipped}, "
            f"Errors: {total_errors}."
        )

        if test_student_id:
            message += f"\nTest student: {test_student_id}"

        if error_details:
            message += (
                "\nError details:\n" + "\n".join(error_details)
            )

        if dry_run:
            transaction.set_rollback(True)
            message += (
                "\nDRY RUN: All database changes were rolled back."
            )

    return message


# --------------------------------------------------
# AUTOMATIC ANNUAL FEE CLEARANCE - JUNE 30
# --------------------------------------------------

@transaction.atomic
def run_annual_fee_clearance(
    today=None,
    dry_run=False,
    test_student_id=None,
):
    """
    June 30: Clear only the remaining fee for each active student's
    current academic year.

    No previous payment: generate the full fee.
    Partial payment: generate only the remaining balance.
    Fully paid: generate nothing.
    Recalculate the balance whenever the function runs.
    """

    today = today or timezone.localdate()

    if (today.month, today.day) != (6, 30):
        return "Automatic fee clearance is allowed only on June 30."

    profiles_query = StudentProfile.objects.filter(
        graduated=False
    ).order_by("id")

    if test_student_id:
        profiles_query = profiles_query.filter(
            student_id=test_student_id
        )

    processed = 0
    skipped = 0
    total_generated = Decimal("0.00")
    errors = []

    for profile in profiles_query:
        try:
            with transaction.atomic():
                fee_record = (
                    FeeRecord.objects
                    .select_for_update()
                    .filter(
                        student=profile,
                        academic_year=profile.year,
                    )
                    .first()
                )

                if not fee_record:
                    skipped += 1
                    errors.append(
                        f"Student {profile.student_id}: "
                        f"Current Year {profile.year} fee record not found."
                    )
                    continue

                confirmed_amount = (
                    fee_record.payments.filter(
                        status="CONFIRMED"
                    ).aggregate(
                        total=Sum("amount")
                    )["total"] or Decimal("0.00")
                )

                remaining = max(
                    fee_record.total_fee - confirmed_amount,
                    Decimal("0.00"),
                )

                if remaining <= 0:
                    skipped += 1
                    continue

                reference = (
                    f"AUTO_FEE_CLEARANCE_{today.year}"
                    f"_YEAR_{profile.year}"
                )

                if not dry_run:
                    FeePayment.objects.create(
                        fee_record=fee_record,
                        amount=remaining,
                        payment_method="CASH",
                        status="CONFIRMED",
                        payment_date=today,
                        reference=reference,
                        notes=(
                            "Automatic annual fee clearance "
                            "on June 30."
                        ),
                    )

                total_generated += remaining
                processed += 1

        except Exception as error:
            errors.append(
                f"Student {profile.student_id}: "
                f"{type(error).__name__}: {error}"
            )

    message = (
        f"Annual fee clearance for {today}. "
        f"Students processed: {processed}. "
        f"Students skipped: {skipped}. "
        f"Automatic payments generated: ₹{total_generated}."
    )

    if test_student_id:
        message += f"\nTest student: {test_student_id}"

    if dry_run:
        message += " DRY RUN: No payments were saved."

    if errors:
        message += "\nErrors:\n" + "\n".join(errors)

    return message


# --------------------------------------------------
# SEMESTER PROMOTION AND GRADUATION
# --------------------------------------------------

@transaction.atomic
def run_semester_promotion(
    today=None,
    dry_run=False,
    test_student_id=None,
):
    """
    June 30: Clear annual fees and graduate Semester 8 students.
    December 16: 1->2, 3->4, 5->6, 7->8.
    July 1: 2->3, 4->5, 6->7.

    Annual year increases only on July 1.
    Graduation is separate from marks generation.
    """

    today = today or timezone.localdate()

    is_july_promotion = (today.month, today.day) == (7, 1)
    is_december_promotion = (today.month, today.day) == (12, 16)
    is_graduation_date = (today.month, today.day) == (6, 30)

    # JUNE 30: AUTOMATIC FEE CLEARANCE AND GRADUATION

    if is_graduation_date:

        fee_result = run_annual_fee_clearance(
            today=today,
            dry_run=dry_run,
            test_student_id=test_student_id,
        )

        graduating_query = (
            StudentAcademicRecord.objects
            .select_for_update()
            .select_related("student")
            .filter(
                current_semester=8,
                student__graduated=False,
            )
        )

        if test_student_id:
            graduating_query = graduating_query.filter(
                student__student_id=test_student_id
            )

        graduating_records = list(graduating_query)

        if dry_run:
            return (
                f"{fee_result}\n"
                f"Dry run: {len(graduating_records)} Semester 8 "
                f"students are eligible for graduation on {today}. "
                "No records were changed."
            )

        graduated_count = 0

        for record in graduating_records:
            record.student.graduated = True
            record.student.save(update_fields=["graduated"])
            graduated_count += 1

        return (
            f"{fee_result}\n"
            f"Graduation completed. {graduated_count} "
            f"Semester 8 students graduated on {today}."
        )

    # JULY 1 OR DECEMBER 16: PROMOTION

    if not is_july_promotion and not is_december_promotion:
        return (
            "Promotion or graduation is allowed only on "
            "June 30, July 1 or December 16."
        )

    settings = (
        SemesterPromotionSettings.objects
        .select_for_update()
        .first()
    )

    if not settings:
        return "Promotion settings have not been created."

    if not dry_run and settings.last_run_for == today:
        return "Promotion has already run for this date."

    eligible_semesters = (
        [2, 4, 6]
        if is_july_promotion
        else [1, 3, 5, 7]
    )

    records_query = (
        StudentAcademicRecord.objects
        .select_for_update()
        .select_related("student")
        .filter(
            student__graduated=False,
            current_semester__in=eligible_semesters,
        )
    )

    if test_student_id:
        records_query = records_query.filter(
            student__student_id=test_student_id
        )

    records = list(records_query)

    if dry_run:
        return (
            f"Dry run: {len(records)} students are eligible "
            f"for promotion on {today}. No records were changed."
        )

    promoted = 0

    for record in records:
        student = record.student
        old_semester = record.current_semester
        new_semester = old_semester + 1

        record.current_semester = new_semester
        record.save(
            update_fields=[
                "current_semester",
                "updated_at",
            ]
        )

        if is_july_promotion and old_semester in [2, 4, 6]:
            new_year = student.year + 1

            student.year = new_year
            student.save(update_fields=["year"])

            FeeRecord.objects.get_or_create(
                student=student,
                academic_year=new_year,
                defaults={
                    "total_fee": ANNUAL_FEE,
                    "due_date": today.replace(month=7, day=6),
                },
            )

        SemesterPromotionHistory.objects.get_or_create(
            student=student,
            from_semester=old_semester,
            to_semester=new_semester,
            promoted_on=today,
        )

        promoted += 1

    settings.last_run_for = today
    settings.save(
        update_fields=[
            "last_run_for",
            "updated_at",
        ]
    )

    return (
        f"Promotion completed. {promoted} students advanced "
        f"on {today}."
    )


# --------------------------------------------------
# MANUAL: GENERATE MISSING MARKS FOR ALL CURRENT STUDENTS
# --------------------------------------------------

@transaction.atomic
def generate_missing_marks_for_all_students():
    """
    Generate missing AUTO marks for all existing students.
    Only previous semesters are generated.
    Current-semester marks are not generated.
    STAFF records are protected.
    Existing AUTO values are preserved.
    """

    records = list(
        StudentAcademicRecord.objects
        .select_related("student")
        .filter(student__graduated=False)
    )

    total_generated = 0
    total_staff_protected = 0
    total_subjects_processed = 0
    total_errors = []

    for record in records:
        student = record.student

        for semester in range(1, record.current_semester):
            try:
                result = generate_demo_marks_for_student(
                    student,
                    semester
                )

                total_generated += (
                    result["created"] + result["updated"]
                )
                total_staff_protected += result["skipped_staff"]
                total_subjects_processed += result["subjects"]

            except Exception as error:
                total_errors.append(
                    f"Student {student.student_id}, "
                    f"Semester {semester}: "
                    f"{type(error).__name__}: {error}"
                )

    message = (
        f"Completed. {len(records)} students checked. "
        f"{total_generated} AUTO records generated or updated. "
        f"{total_staff_protected} STAFF records protected. "
        f"{total_subjects_processed} subject entries processed."
    )

    if total_errors:
        message += "\nErrors:\n" + "\n".join(total_errors)

    return message
