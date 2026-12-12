
# Data-preserving timetable migration

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


def copy_old_timetable_data(apps, schema_editor):
    TimetableEntry = apps.get_model("academics", "TimetableEntry")
    TimetableActivity = apps.get_model("academics", "TimetableActivity")
    Timetable = apps.get_model("academics", "Timetable")

    db = schema_editor.connection.alias

    # Copy regular timetable entries
    entries = TimetableEntry.objects.using(db).all()

    for entry in entries.iterator():
        Timetable.objects.using(db).create(
            department=entry.department,
            semester=entry.semester,
            timetable_type="CLASS",
            subject_id=entry.subject_id,
            day=entry.day,
            period=entry.period,
        )

    # Copy project, internship and other activities
    activity_types = {
        "PROJECT": "PROJECT",
        "INTERNSHIP": "INTERNSHIP",
        "SEMINAR": "OTHER",
        "OTHER": "OTHER",
    }

    activities = TimetableActivity.objects.using(db).all()

    for activity in activities.iterator():
        Timetable.objects.using(db).create(
            department=activity.department,
            semester=activity.semester,
            timetable_type=activity_types.get(
                activity.activity_type, "OTHER"
            ),
            subject_id=activity.subject_id,
            day=activity.day,
            period=None,
            start_time=activity.start_time,
            end_time=activity.end_time,
            title=activity.title,
            description=activity.description,
        )


class Migration(migrations.Migration):

    dependencies = [
        (
            "academics",
            "0011_alter_studentacademicrecord_current_semester_and_more",
        ),
    ]

    operations = [
        migrations.CreateModel(
            name="Timetable",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "department",
                    models.CharField(
                        choices=[
                            ("CSE", "Computer Science and Engineering"),
                            ("ECE", "Electronics and Communication Engineering"),
                            ("EEE", "Electrical and Electronics Engineering"),
                            ("CVL", "Civil Engineering"),
                            ("MEC", "Mechanical Engineering"),
                            ("CHE", "Chemical Engineering"),
                        ],
                        max_length=10,
                    ),
                ),
                (
                    "semester",
                    models.PositiveSmallIntegerField(
                        validators=[
                            django.core.validators.MinValueValidator(1),
                            django.core.validators.MaxValueValidator(8),
                        ]
                    ),
                ),
                (
                    "timetable_type",
                    models.CharField(
                        choices=[
                            ("CLASS", "Regular Classes"),
                            ("PROJECT", "Project Work"),
                            ("INTERNSHIP", "Internship"),
                            ("OTHER", "Other Activity"),
                        ],
                        default="CLASS",
                        max_length=15,
                    ),
                ),
                (
                    "day",
                    models.PositiveSmallIntegerField(
                        choices=[
                            (0, "Monday"),
                            (1, "Tuesday"),
                            (2, "Wednesday"),
                            (3, "Thursday"),
                            (4, "Friday"),
                            (5, "Saturday"),
                        ]
                    ),
                ),
                (
                    "period",
                    models.PositiveSmallIntegerField(
                        blank=True,
                        choices=[
                            (1, "9:00 AM - 10:00 AM"),
                            (2, "10:00 AM - 11:00 AM"),
                            (3, "11:00 AM - 12:00 PM"),
                            (4, "12:00 PM - 1:00 PM"),
                            (5, "2:00 PM - 3:00 PM"),
                            (6, "3:00 PM - 4:00 PM"),
                        ],
                        null=True,
                    ),
                ),
                ("start_time", models.TimeField(blank=True, null=True)),
                ("end_time", models.TimeField(blank=True, null=True)),
                ("title", models.CharField(blank=True, max_length=200)),
                ("description", models.TextField(blank=True)),
            ],
            options={
                "ordering": [
                    "department",
                    "semester",
                    "day",
                    "period",
                    "start_time",
                ],
            },
        ),

        migrations.RemoveConstraint(
            model_name="timetableentry",
            name="unique_timetable_department_semester_slot",
        ),

        migrations.AddField(
            model_name="timetable",
            name="subject",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="timetable_items",
                to="academics.subject",
            ),
        ),

        # IMPORTANT: Copy before removing old subject relationships.
        migrations.RunPython(
            copy_old_timetable_data,
            migrations.RunPython.noop,
        ),

        migrations.RemoveField(
            model_name="timetableactivity",
            name="subject",
        ),

        migrations.DeleteModel(
            name="TimetableActivity",
        ),

        migrations.RemoveField(
            model_name="timetableentry",
            name="subject",
        ),

        migrations.AddConstraint(
            model_name="timetable",
            constraint=models.UniqueConstraint(
                condition=models.Q(
                    ("period__isnull", False),
                    ("timetable_type", "CLASS"),
                ),
                fields=("department", "semester", "day", "period"),
                name="unique_timetable_class_period",
            ),
        ),

        migrations.DeleteModel(
            name="TimetableEntry",
        ),
    ]
