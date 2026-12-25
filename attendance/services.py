
from datetime import date, timedelta
from math import ceil
import random

from django.db import transaction

from accounts.models import StudentProfile
from academics.models import Timetable
from attendance.models import (
    SemesterCalendar,
    AttendanceSession,
    AttendanceRecord,
    AttendanceTarget,
    is_student_eligible_for_semester,
)


def get_semester_calendar_dates(admission_year, semester):
    """
    Calculate the academic year and date range for a semester.
    """
    start_year = admission_year + ((semester - 1) // 2)
    academic_year = f"{start_year}-{start_year + 1}"

    if semester in (1, 3, 5, 7):
        start_date = date(start_year, 7, 1)
        end_date = date(start_year, 12, 15)
    else:
        start_date = date(start_year, 12, 16)
        end_date = date(start_year + 1, 6, 30)

    return academic_year, start_date, end_date


def ensure_semester_calendars_for_student(student):
    """
    Create missing semester calendars without changing existing calendars.
    """
    if not hasattr(student, "academic_record"):
        return {
            "created": 0,
            "existing": 0,
        }

    current_semester = student.academic_record.current_semester

    created_count = 0
    existing_count = 0

    with transaction.atomic():
        for semester in range(1, current_semester + 1):
            academic_year, start_date, end_date = (
                get_semester_calendar_dates(
                    student.admission_year,
                    semester,
                )
            )

            calendar, created = SemesterCalendar.objects.get_or_create(
                semester=semester,
                academic_year=academic_year,
                defaults={
                    "start_date": start_date,
                    "end_date": end_date,
                    "is_active": False,
                },
            )

            if created:
                created_count += 1
            else:
                existing_count += 1

    return {
        "created": created_count,
        "existing": existing_count,
    }


def ensure_semester_calendars_for_all_students():
    """
    Ensure historical and current semester calendars exist.
    """
    total_created = 0
    total_existing = 0
    total_students = 0

    students = (
        StudentProfile.objects
        .filter(
            graduated=False,
            academic_record__isnull=False,
        )
        .select_related("academic_record")
        .order_by("student_id")
    )

    for student in students:
        result = ensure_semester_calendars_for_student(student)

        total_created += result["created"]
        total_existing += result["existing"]
        total_students += 1

    return {
        "students_processed": total_students,
        "calendars_created": total_created,
        "calendars_already_existing": total_existing,
    }


def get_or_create_attendance_target(student, calendar):
    """
    Get the saved random target for this student's semester.

    The target is selected only once and is not changed on later runs.
    """
    target, created = AttendanceTarget.objects.get_or_create(
        student=student,
        calendar=calendar,
        defaults={
            "target_percentage": random.randint(75, 100),
        },
    )

    return target


def assign_automatic_attendance(
    student,
    calendar,
    semester_sessions,
    records_by_session,
    new_records,
):
    """
    Assign PRESENT or ABSENT only to new or unfinished AUTO records.

    Existing STAFF records and finalized AUTO records are never changed.
    """
    if not new_records:
        return 0

    target = get_or_create_attendance_target(
        student,
        calendar,
    )

    staff_total = 0
    staff_present = 0
    finalized_auto_present = 0
    unfinished_auto_records = []

    for session in semester_sessions:
        record = records_by_session.get(session.pk)

        if record is None:
            continue

        if record.source == "STAFF":
            staff_total += 1

            if record.status == "PRESENT":
                staff_present += 1

        elif record.source == "AUTO":
            if record.status == "PRESENT":
                finalized_auto_present += 1

            elif record.status == "PENDING":
                unfinished_auto_records.append(record)

    if not unfinished_auto_records:
        return 0

    # Total attendance records across the semester, including
    # STAFF records and all AUTO records.
    total_records = (
        staff_total
        + sum(
            1
            for record in records_by_session.values()
            if record.source == "AUTO"
        )
    )

    required_present = ceil(
        total_records * target.target_percentage / 100
    )

    # Existing finalized attendance is preserved.
    present_needed = (
        required_present
        - staff_present
        - finalized_auto_present
    )

    present_needed = max(0, present_needed)
    present_needed = min(
        present_needed,
        len(unfinished_auto_records),
    )

    # Randomly select which unfinished AUTO records are PRESENT.
    random.shuffle(unfinished_auto_records)

    updated_count = 0

    for index, record in enumerate(unfinished_auto_records):
        if index < present_needed:
            new_status = "PRESENT"
        else:
            new_status = "ABSENT"

        if record.status != new_status:
            record.status = new_status
            record.save(update_fields=["status"])
            updated_count += 1

    return updated_count


def generate_historical_attendance_for_student(
    student,
    today=None,
    attendance_date=None,
):
    """
    Generate attendance for all eligible semesters.

    Rules:
    - Existing STAFF records are never changed.
    - Finalized AUTO records are never changed.
    - New missing records are created as AUTO.
    - AUTO attendance targets a saved percentage between 75% and 100%.
    - Daily mode creates records only for attendance_date.
    - Normal mode generates historical sessions and records.
    - Semester 8 uses PROJECT and INTERNSHIP timetable entries.
    - Semesters 1-7 use CLASS timetable entries.
    """

    if today is None:
        today = date.today()

    if attendance_date is not None and attendance_date > today:
        raise ValueError(
            "Future attendance dates cannot be generated."
        )

    if not hasattr(student, "academic_record"):
        return {
            "sessions_created": 0,
            "records_created": 0,
            "records_updated": 0,
            "sessions_skipped": 0,
        }

    ensure_semester_calendars_for_student(student)

    current_semester = student.academic_record.current_semester

    total_sessions_created = 0
    total_records_created = 0
    total_records_updated = 0
    total_sessions_skipped = 0

    with transaction.atomic():

        for semester in range(1, current_semester + 1):

            academic_year, start_date, end_date = (
                get_semester_calendar_dates(
                    student.admission_year,
                    semester,
                )
            )

            calendar = SemesterCalendar.objects.filter(
                semester=semester,
                academic_year=academic_year,
            ).first()

            if calendar is None:
                continue

            if not is_student_eligible_for_semester(
                student,
                calendar,
            ):
                continue

            semester_last_date = min(
                calendar.end_date,
                today,
            )

            # Daily mode processes only the requested date.
            if attendance_date is not None:

                if not (
                    calendar.start_date
                    <= attendance_date
                    <= semester_last_date
                ):
                    continue

                generation_start_date = attendance_date
                generation_end_date = attendance_date

            else:
                # Registration/historical mode generates all
                # eligible sessions up to today.
                generation_start_date = calendar.start_date
                generation_end_date = semester_last_date

            if generation_start_date > generation_end_date:
                continue

            if semester == 8:
                allowed_types = ["PROJECT", "INTERNSHIP"]
            else:
                allowed_types = ["CLASS"]

            timetables = list(
                Timetable.objects.filter(
                    department=student.department,
                    semester=semester,
                    timetable_type__in=allowed_types,
                )
                .select_related("subject")
                .order_by(
                    "day",
                    "period",
                    "start_time",
                )
            )

            if not timetables:
                continue

            # Create sessions only within the permitted date range.
            current_date = generation_start_date

            while current_date <= generation_end_date:

                weekday = current_date.weekday()

                # Monday to Saturday.
                if weekday <= 5:

                    matching_timetables = [
                        timetable
                        for timetable in timetables
                        if timetable.day == weekday
                    ]

                    for timetable in matching_timetables:

                        session, created = (
                            AttendanceSession.objects.get_or_create(
                                timetable=timetable,
                                session_date=current_date,
                                defaults={
                                    "calendar": calendar,
                                    "status": "SCHEDULED",
                                },
                            )
                        )

                        if created:
                            total_sessions_created += 1

                        if session.calendar_id != calendar.id:
                            total_sessions_skipped += 1
                            continue

                        if session.status == "CANCELLED":
                            total_sessions_skipped += 1
                            continue

                current_date += timedelta(days=1)

            # Fetch all sessions for this semester up to today.
            semester_sessions = list(
                AttendanceSession.objects.filter(
                    calendar=calendar,
                    timetable__in=timetables,
                    session_date__gte=calendar.start_date,
                    session_date__lte=semester_last_date,
                )
                .exclude(status="CANCELLED")
                .select_related("timetable")
                .order_by(
                    "session_date",
                    "timetable__day",
                    "timetable__period",
                    "pk",
                )
            )

            if not semester_sessions:
                continue

            # Normal mode creates records for all sessions.
            # Daily mode creates records only for the requested date.
            if attendance_date is None:
                sessions_for_record_creation = semester_sessions
            else:
                sessions_for_record_creation = [
                    session
                    for session in semester_sessions
                    if session.session_date == attendance_date
                ]

            # Fetch all existing attendance records for the semester.
            existing_records = (
                AttendanceRecord.objects.filter(
                    student=student,
                    session__in=semester_sessions,
                )
                .select_related(
                    "session",
                    "session__timetable",
                )
            )

            records_by_session = {
                record.session_id: record
                for record in existing_records
            }

            new_records = []

            # Create missing records without touching existing ones.
            for session in sessions_for_record_creation:

                if session.pk in records_by_session:
                    continue

                record, created = (
                    AttendanceRecord.objects.get_or_create(
                        session=session,
                        student=student,
                        defaults={
                            "status": "PENDING",
                            "source": "AUTO",
                            "marked_by": None,
                        },
                    )
                )

                if created:
                    total_records_created += 1
                    new_records.append(record)

                records_by_session[session.pk] = record

            # Include unfinished AUTO records from an interrupted
            # previous run, but never change finalized AUTO records.
            unfinished_records = [
                record
                for record in records_by_session.values()
                if (
                    record.source == "AUTO"
                    and record.status == "PENDING"
                )
            ]

            # Assign attendance to new and unfinished AUTO records.
            updated_count = assign_automatic_attendance(
                student=student,
                calendar=calendar,
                semester_sessions=semester_sessions,
                records_by_session=records_by_session,
                new_records=unfinished_records,
            )

            total_records_updated += updated_count

    return {
        "sessions_created": total_sessions_created,
        "records_created": total_records_created,
        "records_updated": total_records_updated,
        "sessions_skipped": total_sessions_skipped,
    }


def generate_historical_attendance_for_all_students(
    today=None,
    attendance_date=None,
):
    """
    Generate missing and automatic attendance for all eligible students.

    Safe to run repeatedly:
    - STAFF records are protected.
    - Finalized AUTO records are protected.
    - Missing records are created only once.
    """

    if today is None:
        today = date.today()

    if attendance_date is not None and attendance_date > today:
        raise ValueError(
            "Future attendance dates cannot be generated."
        )

    students = (
        StudentProfile.objects
        .filter(
            graduated=False,
            academic_record__isnull=False,
        )
        .select_related("academic_record")
        .order_by("student_id")
    )

    total_students = 0
    total_sessions_created = 0
    total_records_created = 0
    total_records_updated = 0
    total_sessions_skipped = 0

    for student in students:

        result = generate_historical_attendance_for_student(
            student,
            today=today,
            attendance_date=attendance_date,
        )

        total_students += 1

        total_sessions_created += result["sessions_created"]
        total_records_created += result["records_created"]
        total_records_updated += result["records_updated"]
        total_sessions_skipped += result["sessions_skipped"]

    return {
        "students_processed": total_students,
        "sessions_created": total_sessions_created,
        "records_created": total_records_created,
        "records_updated": total_records_updated,
        "sessions_skipped": total_sessions_skipped,
    }
