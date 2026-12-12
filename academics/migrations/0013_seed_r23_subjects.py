
from django.db import migrations


def seed_r23_subjects(apps, schema_editor):
    from django.core.management import call_command

    call_command("import_r23_subjects")


class Migration(migrations.Migration):

    dependencies = [
        ("academics", "0012_timetable_remove_timetableactivity_subject_and_more"),
    ]

    operations = [
        migrations.RunPython(
            seed_r23_subjects,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
