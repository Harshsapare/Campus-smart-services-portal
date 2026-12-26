
from datetime import date, timedelta
from math import ceil
from time import monotonic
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


BATCH_SIZE = 500


def log_attendance_timing(message, started=None):
    if started is not None:
        elapsed = monotonic() - started
        print(
            f"[ATTENDANCE DEBUG] {message} | {elapsed:.2f} seconds",
            flush=True,
        )
    else:
        print(
            f"[ATTENDANCE DEBUG] {message}",
            flush=True,
        )


def get_semester_calendar_dates(admission_year, semester):
    """Calculate the academic year and date range for a semester."""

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
    """Create missing semester calendars without changing existing calendars."""

    if not hasattr(student, "academic_record"):
        return {"created": 0, "existing": 0}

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

            _, created = SemesterCalendar.objects.get_or_create(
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
    """Ensure historical and current semester calendars exist."""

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
    """Get the saved random target for this student's semester."""

    target, _ = AttendanceTarget.objects.get_or_create(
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
    Assign PRESENT or ABSENT only to unfinished AUTO records.

    STAFF records and finalized AUTO records are never changed.
    """

    if not new_records:
        return 0

    target = get_or_create_attendance_target(student, calendar)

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

    random.shuffle(unfinished_auto_records)

    updated_records = []

    for index, record in enumerate(unfinished_auto_records):
        new_status = (
            "PRESENT" if index < present_needed else "ABSENT"
        )

        if record.status != new_status:
            record.status = new_status
            updated_records.append(record)

    if updated_records:
        AttendanceRecord.objects.bulk_update(
            updated_records,
            ["status"],
            batch_size=BATCH_SIZE,
        )

    return len(updated_records)


def _create_missing_sessions(
    calendar,
    timetables,
    start_date,
    end_date,
):
    """
    Create missing sessions in batches.

    Existing sessions, including sessions belonging to another calendar,
    are not changed.
    """

    if not timetables:
        return 0, 0

    timetable_ids = [item.pk for item in timetables]

    existing_sessions = AttendanceSession.objects.filter(
        timetable_id__in=timetable_ids,
        session_date__gte=start_date,
        session_date__lte=end_date,
    )

    existing_by_key = {
        (session.timetable_id, session.session_date): session
        for session in existing_sessions.only(
            "id",
            "timetable_id",
            "session_date",
            "calendar_id",
            "status",
        )
    }

    timetables_by_day = {}

    for timetable in timetables:
        subject_department = timetable.subject.department

        if subject_department != timetable.department:
            raise ValueError(
                f"Timetable {timetable.pk} has a subject department "
                "that does not match its timetable department."
            )

        timetables_by_day.setdefault(
            timetable.day,
            [],
        ).append(timetable)

    new_sessions = []
    current_date = start_date

    while current_date <= end_date:
        weekday = current_date.weekday()

        # Monday to Saturday.
        if weekday <= 5:
            for timetable in timetables_by_day.get(weekday, []):
                key = (timetable.pk, current_date)

                if key in existing_by_key:
                    continue

                new_sessions.append(
                    AttendanceSession(
                        calendar=calendar,
                        timetable=timetable,
                        session_date=current_date,
                        status="SCHEDULED",
                    )
                )

        current_date += timedelta(days=1)

    if new_sessions:
        AttendanceSession.objects.bulk_create(
            new_sessions,
            batch_size=BATCH_SIZE,
            ignore_conflicts=True,
        )

    # Refetch because bulk_create with ignore_conflicts does not reliably
    # populate primary keys for every inserted object.
    refreshed_sessions = AttendanceSession.objects.filter(
        timetable_id__in=timetable_ids,
        session_date__gte=start_date,
        session_date__lte=end_date,
    ).only(
        "id",
        "timetable_id",
        "session_date",
        "calendar_id",
        "status",
    )

    refreshed_by_key = {
        (session.timetable_id, session.session_date): session
        for session in refreshed_sessions
    }

    created_count = sum(
        1
        for key in refreshed_by_key
        if key not in existing_by_key
        and refreshed_by_key[key].calendar_id == calendar.pk
    )

    skipped_count = sum(
        1
        for session in refreshed_by_key.values()
        if (
            session.calendar_id == calendar.pk
            and session.status == "CANCELLED"
        )
    )

    # Sessions belonging to another calendar are also skipped.
    skipped_count += sum(
        1
        for key, session in refreshed_by_key.items()
        if (
            start_date <= key[1] <= end_date
            and session.calendar_id != calendar.pk
        )
    )

    return created_count, skipped_count


def _create_missing_attendance_records(
    student,
    semester_sessions,
):
    """Create missing AUTO attendance records in batches."""

    if not semester_sessions:
        return {}, 0

    session_ids = [session.pk for session in semester_sessions]

    existing_records = AttendanceRecord.objects.filter(
        student=student,
        session_id__in=session_ids,
    )

    records_by_session = {
        record.session_id: record
        for record in existing_records
    }

    existing_session_ids = set(records_by_session)

    missing_records = [
        AttendanceRecord(
            session_id=session.pk,
            student_id=student.pk,
            status="PENDING",
            source="AUTO",
            marked_by_id=None,
        )
        for session in semester_sessions
        if session.pk not in existing_session_ids
    ]

    if missing_records:
        AttendanceRecord.objects.bulk_create(
            missing_records,
            batch_size=BATCH_SIZE,
            ignore_conflicts=True,
        )

    # Refetch all records so we also pick up any records created
    # concurrently by another process.
    refreshed_records = AttendanceRecord.objects.filter(
        student=student,
        session_id__in=session_ids,
    ).select_related("session")

    records_by_session = {
        record.session_id: record
        for record in refreshed_records
    }

    created_count = sum(
        1
        for session_id in records_by_session
        if session_id not in existing_session_ids
    )

    return records_by_session, created_count


def generate_historical_attendance_for_student(
    student,
    today=None,
    attendance_date=None,
):
    """
    Generate attendance for all eligible semesters.

    - STAFF records are never changed.
    - Finalized AUTO records are never changed.
    - Missing records are created as AUTO.
    - AUTO attendance uses the saved target percentage.
    - Daily mode creates records only for attendance_date.
    - Normal mode generates historical sessions and records.
    - Semester 8 uses PROJECT and INTERNSHIP timetable entries.
    - Semesters 1-7 use CLASS timetable entries.
    """

    function_start = monotonic()

    log_attendance_timing(
        f"START student={student.student_id}"
    )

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

    stage_start = monotonic()

    ensure_semester_calendars_for_student(student)

    log_attendance_timing(
        "Semester calendar preparation finished",
        stage_start,
    )

    current_semester = student.academic_record.current_semester

    log_attendance_timing(
        f"Student={student.student_id}, "
        f"current_semester={current_semester}"
    )

    total_sessions_created = 0
    total_records_created = 0
    total_records_updated = 0
    total_sessions_skipped = 0

    for semester in range(1, current_semester + 1):
        semester_start = monotonic()

        log_attendance_timing(
            f"START semester={semester}, "
            f"student={student.student_id}"
        )

        academic_year, _, _ = get_semester_calendar_dates(
            student.admission_year,
            semester,
        )

        calendar = SemesterCalendar.objects.filter(
            semester=semester,
            academic_year=academic_year,
        ).first()

        if calendar is None:
            log_attendance_timing(
                f"Semester {semester}: calendar not found; skipping"
            )
            continue

        if not is_student_eligible_for_semester(student, calendar):
            log_attendance_timing(
                f"Semester {semester}: student not eligible; skipping"
            )
            continue

        semester_last_date = min(calendar.end_date, today)

        if attendance_date is not None:
            if not (
                calendar.start_date
                <= attendance_date
                <= semester_last_date
            ):
                log_attendance_timing(
                    f"Semester {semester}: requested date outside "
                    "semester range; skipping"
                )
                continue

            generation_start_date = attendance_date
            generation_end_date = attendance_date
        else:
            generation_start_date = calendar.start_date
            generation_end_date = semester_last_date

        if generation_start_date > generation_end_date:
            log_attendance_timing(
                f"Semester {semester}: date range empty; skipping"
            )
            continue

        allowed_types = (
            ["PROJECT", "INTERNSHIP"]
            if semester == 8
            else ["CLASS"]
        )

        stage_start = monotonic()

        timetables = list(
            Timetable.objects.filter(
                department=student.department,
                semester=semester,
                timetable_type__in=allowed_types,
            )
            .select_related("subject")
            .order_by("day", "period", "start_time")
        )

        log_attendance_timing(
            f"Semester {semester}: "
            f"{len(timetables)} timetables fetched",
            stage_start,
        )

        if not timetables:
            log_attendance_timing(
                f"Semester {semester}: no timetables; skipping"
            )
            continue

        with transaction.atomic():

            # 1. Create missing sessions.
            stage_start = monotonic()

            log_attendance_timing(
                f"Semester {semester}: creating missing sessions"
            )

            sessions_created, sessions_skipped = (
                _create_missing_sessions(
                    calendar=calendar,
                    timetables=timetables,
                    start_date=generation_start_date,
                    end_date=generation_end_date,
                )
            )

            log_attendance_timing(
                f"Semester {semester}: session creation finished",
                stage_start,
            )

            total_sessions_created += sessions_created
            total_sessions_skipped += sessions_skipped

            timetable_ids = [item.pk for item in timetables]

            # 2. Fetch all existing sessions in this semester.
            stage_start = monotonic()

            semester_sessions = list(
                AttendanceSession.objects.filter(
                    calendar=calendar,
                    timetable_id__in=timetable_ids,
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

            log_attendance_timing(
                f"Semester {semester}: "
                f"fetched {len(semester_sessions)} sessions",
                stage_start,
            )

            if not semester_sessions:
                log_attendance_timing(
                    f"Semester {semester}: no sessions found"
                )
                continue

            # 3. Daily mode creates records only for the requested date.
            if attendance_date is not None:
                sessions_for_record_creation = [
                    session
                    for session in semester_sessions
                    if session.session_date == attendance_date
                ]
            else:
                sessions_for_record_creation = semester_sessions

            # 4. Create missing records only for the required sessions.
            stage_start = monotonic()

            _, records_created = _create_missing_attendance_records(
                student=student,
                semester_sessions=sessions_for_record_creation,
            )

            log_attendance_timing(
                f"Semester {semester}: "
                f"attendance record creation finished",
                stage_start,
            )

            total_records_created += records_created

            # 5. Fetch ALL existing semester records, including previous dates.
            # This preserves the full-semester attendance calculation in daily mode.
            stage_start = monotonic()

            records_by_session = {
                record.session_id: record
                for record in AttendanceRecord.objects.filter(
                    student=student,
                    session_id__in=[
                        session.pk for session in semester_sessions
                    ],
                )
            }

            log_attendance_timing(
                f"Semester {semester}: "
                f"fetched {len(records_by_session)} attendance records",
                stage_start,
            )

            # 6. Include unfinished AUTO records from earlier runs.
            unfinished_records = [
                record
                for record in records_by_session.values()
                if (
                    record.source == "AUTO"
                    and record.status == "PENDING"
                )
            ]

            # 7. Assign automatic attendance.
            stage_start = monotonic()

            updated_count = assign_automatic_attendance(
                student=student,
                calendar=calendar,
                semester_sessions=semester_sessions,
                records_by_session=records_by_session,
                new_records=unfinished_records,
            )

            log_attendance_timing(
                f"Semester {semester}: "
                f"automatic attendance assignment finished",
                stage_start,
            )

            total_records_updated += updated_count

        log_attendance_timing(
            f"END semester={semester}",
            semester_start,
        )

    log_attendance_timing(
        f"FINISHED student={student.student_id}",
        function_start,
    )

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
    """Generate missing and automatic attendance for all eligible students."""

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
