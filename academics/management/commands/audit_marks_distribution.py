
from django.core.management.base import BaseCommand
from academics.models import StudentMark


class Command(BaseCommand):
    help = "Audit existing marks without changing any records."

    def handle(self, *args, **options):
        self.stdout.write("\n========== MARKS DISTRIBUTION AUDIT ==========\n")

        total_marks = StudentMark.objects.count()
        staff_marks = StudentMark.objects.filter(mark_source="STAFF").count()
        auto_marks = StudentMark.objects.filter(mark_source="AUTO").count()

        self.stdout.write(f"Total mark records: {total_marks}")
        self.stdout.write(f"STAFF records: {staff_marks}")
        self.stdout.write(f"AUTO records: {auto_marks}")

        self.stdout.write("\n--- SUBJECT-WISE DISTRIBUTION ---\n")

        groups = (
            StudentMark.objects
            .values(
                "subject_id",
                "subject__department",
                "semester",
                "subject__subject_code",
                "subject__subject_name",
            )
            .distinct()
            .order_by(
                "subject__department",
                "semester",
                "subject__subject_code",
            )
        )

        for group in groups:
            marks = StudentMark.objects.filter(
                subject_id=group["subject_id"],
                semester=group["semester"],
            ).select_related("student", "subject")

            pass_count = 0
            fail_count = 0
            pending_count = 0
            staff_count = 0
            auto_count = 0

            for mark in marks:
                if mark.result_status == "Pass":
                    pass_count += 1
                elif mark.result_status == "Fail":
                    fail_count += 1
                else:
                    pending_count += 1

                if mark.mark_source == "STAFF":
                    staff_count += 1
                else:
                    auto_count += 1

            total = pass_count + fail_count + pending_count

            self.stdout.write(
                f'{group["subject__department"]} | '
                f'Sem {group["semester"]} | '
                f'{group["subject__subject_code"]} - '
                f'{group["subject__subject_name"]} | '
                f'Total: {total} | '
                f'Pass: {pass_count} | '
                f'Fail: {fail_count} | '
                f'Pending: {pending_count} | '
                f'STAFF: {staff_count} | '
                f'AUTO: {auto_count}'
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\nAudit completed. No database records were changed."
            )
        )
