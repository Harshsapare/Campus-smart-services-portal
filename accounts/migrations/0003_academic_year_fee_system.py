
from django.db import migrations, models
import django.db.models.deletion


def migrate_existing_fee_data(apps, schema_editor):
    FeeRecord = apps.get_model("accounts", "FeeRecord")
    FeePayment = apps.get_model("accounts", "FeePayment")

    for record in FeeRecord.objects.select_related("student").all():
        record.academic_year = record.student.year
        record.save(update_fields=["academic_year"])

    FeePayment.objects.filter(
        notes="Demo online payment"
    ).update(
        payment_method="ONLINE_DEMO"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_studentprofile_admission_year_and_more"),
    ]

    operations = [

        migrations.AddField(
            model_name="feerecord",
            name="academic_year",
            field=models.PositiveIntegerField(
                choices=[
                    (1, "First Year"),
                    (2, "Second Year"),
                    (3, "Third Year"),
                    (4, "Fourth Year"),
                ],
                null=True,
                blank=True,
            ),
        ),

        migrations.AddField(
            model_name="feepayment",
            name="payment_method",
            field=models.CharField(
                max_length=20,
                choices=[
                    ("ONLINE_DEMO", "Online (Demo)"),
                    ("CASH", "Cash (Management)"),
                ],
                default="CASH",
            ),
        ),

        migrations.RunPython(
            migrate_existing_fee_data,
            migrations.RunPython.noop,
        ),

        migrations.AlterField(
            model_name="feerecord",
            name="academic_year",
            field=models.PositiveIntegerField(
                choices=[
                    (1, "First Year"),
                    (2, "Second Year"),
                    (3, "Third Year"),
                    (4, "Fourth Year"),
                ],
            ),
        ),

        migrations.AlterField(
            model_name="feerecord",
            name="student",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="fee_records",
                to="accounts.studentprofile",
            ),
        ),

        migrations.AlterModelOptions(
            name="feerecord",
            options={
                "ordering": ["student", "academic_year"],
            },
        ),

        migrations.AddConstraint(
            model_name="feerecord",
            constraint=models.UniqueConstraint(
                fields=("student", "academic_year"),
                name="unique_student_academic_fee",
            ),
        ),
    ]
