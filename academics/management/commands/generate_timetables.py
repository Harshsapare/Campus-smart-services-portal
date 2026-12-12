
import random

from django.core.management.base import BaseCommand
from django.db import transaction

from academics.models import Subject, Timetable


class Command(BaseCommand):
    help = "Generate and permanently save student timetables and project activities."

    def handle(self, *args, **options):
        days = range(6)
        periods = range(1, 7)
        total_slots = 36

        departments = (
            Subject.objects.filter(
                regulation="R23",
                is_active=True,
            )
            .order_by()
            .values_list("department", flat=True)
            .distinct()
        )

        created_timetable_count = 0
        skipped_timetable_count = 0
        created_activity_count = 0
        skipped_activity_count = 0

        for department in departments:

            # NORMAL TIMETABLES: SEMESTERS 1 TO 7
            for semester in range(1, 8):

                if Timetable.objects.filter(
                    department=department,
                    semester=semester,
                    timetable_type="CLASS",
                ).exists():
                    skipped_timetable_count += 1
                    continue

                subjects = list(
                    Subject.objects.filter(
                        department=department,
                        semester=semester,
                        regulation="R23",
                        is_active=True,
                        credits__gt=0,
                    )
                )

                if not subjects:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Skipped normal timetable: {department}, "
                            f"Semester {semester}: No eligible subjects."
                        )
                    )
                    continue

                compulsory_subjects = []
                elective_groups = {}

                for subject in subjects:
                    if subject.elective_group:
                        elective_groups.setdefault(
                            subject.elective_group, []
                        ).append(subject)
                    else:
                        compulsory_subjects.append(subject)

                selected_subjects = compulsory_subjects[:]

                for group_subjects in elective_groups.values():
                    selected_subjects.append(
                        random.choice(group_subjects)
                    )

                if not selected_subjects:
                    continue

                random.shuffle(selected_subjects)

                timetable_subjects = []

                while len(timetable_subjects) < total_slots:
                    batch = selected_subjects[:]
                    random.shuffle(batch)
                    timetable_subjects.extend(batch)

                timetable_subjects = timetable_subjects[:total_slots]

                entries = []

                for day in days:
                    for period in periods:
                        index = day * 6 + (period - 1)

                        entries.append(
                            Timetable(
                                department=department,
                                semester=semester,
                                timetable_type="CLASS",
                                day=day,
                                period=period,
                                subject=timetable_subjects[index],
                            )
                        )

                with transaction.atomic():
                    Timetable.objects.bulk_create(entries)

                created_timetable_count += len(entries)

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Generated normal timetable: {department}, "
                        f"Semester {semester}"
                    )
                )

            # PROJECT / INTERNSHIP ACTIVITIES: SEMESTERS 7 AND 8
            for semester in (7, 8):

                if Timetable.objects.filter(
                    department=department,
                    semester=semester,
                ).exclude(timetable_type="CLASS").exists():
                    skipped_activity_count += 1
                    continue

                activity_subjects = list(
                    Subject.objects.filter(
                        department=department,
                        semester=semester,
                        regulation="R23",
                        is_active=True,
                        course_category__in=[
                            "PROJECT",
                            "INTERNSHIP",
                        ],
                    ).order_by("subject_code")
                )

                if not activity_subjects:
                    self.stdout.write(
                        self.style.WARNING(
                            f"No project/internship activities found: "
                            f"{department}, Semester {semester}"
                        )
                    )
                    continue

                activities = []

                for index, subject in enumerate(activity_subjects):
                    if subject.course_category == "PROJECT":
                        activity_type = "PROJECT"
                        title = f"Project Work - {subject.subject_name}"
                    else:
                        activity_type = "INTERNSHIP"
                        title = f"Internship - {subject.subject_name}"

                    activities.append(
                        Timetable(
                            department=department,
                            semester=semester,
                            timetable_type=activity_type,
                            subject=subject,
                            title=title,
                            description=(
                                "Project or internship activity. "
                                "The administrator can update the day, "
                                "time and description."
                            ),
                            day=index % 6,
                            period=None,
                            start_time=None,
                            end_time=None,
                        )
                    )

                with transaction.atomic():
                    Timetable.objects.bulk_create(activities)

                created_activity_count += len(activities)

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Generated activity schedule: {department}, "
                        f"Semester {semester}"
                    )
                )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Generation completed."))
        self.stdout.write(
            f"Normal timetable entries created: {created_timetable_count}"
        )
        self.stdout.write(
            f"Existing normal timetables preserved: {skipped_timetable_count}"
        )
        self.stdout.write(
            f"Project/internship activities created: {created_activity_count}"
        )
        self.stdout.write(
            f"Existing activity schedules preserved: {skipped_activity_count}"
        )
