
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .decorators import student_required
from .models import StudentProfile, FeeRecord, FeePayment


def payment_method(payment):
    if payment.payment_method == "ONLINE_DEMO":
        return "Online (Demo)"
    if payment.payment_method == "CASH":
        return "Cash (Management)"
    if payment.notes == "Demo online payment":
        return "Online (Demo)"
    return "Cash (Management)"


def remaining_fee_records():
    """
    Current and future fee records for every student.
    """
    return (
        FeeRecord.objects
        .filter(academic_year__gte=F("student__year"))
        .select_related("student", "student__user")
        .prefetch_related("payments")
        .order_by("student__student_id", "academic_year")
    )



@student_required
@require_GET
def student_fee_status(request):
    profile = StudentProfile.objects.filter(
        user=request.user
    ).first()

    if not profile:
        return JsonResponse(
            {"error": "Student profile not found."},
            status=404,
        )

    all_fee_records = list(
        FeeRecord.objects
        .filter(student=profile)
        .prefetch_related("payments")
        .order_by("academic_year")
    )

    if not all_fee_records:
        return JsonResponse({
            "has_fee_record": False,
            "message": "Fee details have not been assigned.",
        })

    # Overall course summary: all four years.
    total_fee = sum(
        (record.total_fee for record in all_fee_records),
        Decimal("0.00")
    )

    total_paid = sum(
        (record.paid_amount for record in all_fee_records),
        Decimal("0.00")
    )

    total_pending = max(
        total_fee - total_paid,
        Decimal("0.00")
    )

    # Payable balance: current and future years only.
    payable_records = [
        record for record in all_fee_records
        if record.academic_year >= profile.year
    ]

    payable_pending = sum(
        (record.pending_amount for record in payable_records),
        Decimal("0.00")
    )

    year_wise_fees = []
    payment_history = []

    for record in all_fee_records:
        paid = record.paid_amount
        pending = record.pending_amount

        year_wise_fees.append({
            "academic_year": record.academic_year,
            "academic_year_name": record.academic_year_name,
            "total_fee": str(record.total_fee),
            "paid_amount": str(paid),
            "pending_amount": str(pending),
            "due_date": (
                record.due_date.strftime("%d %b %Y")
                if record.due_date else None
            ),
            "payment_status": record.payment_status,
        })

        for payment in record.payments.all():
            payment_history.append({
                "date": payment.payment_date.strftime("%d %b %Y"),
                "_sort_date": payment.payment_date.isoformat(),
                "_sort_created": payment.created_at.isoformat(),
                "_sort_id": payment.id,
                "academic_year": record.academic_year,
                "academic_year_name": record.academic_year_name,
                "amount": str(payment.amount),
                "method": payment_method(payment),
                "status": payment.get_status_display(),
                "reference": payment.reference or "—",
            })

    # Sort every student's payment history from oldest to newest.
    payment_history.sort(
        key=lambda item: (
            item["_sort_date"],
            item["_sort_created"],
            item["_sort_id"],
        )
    )

    # Remove internal sorting fields before sending JSON.
    for payment in payment_history:
        payment.pop("_sort_date")
        payment.pop("_sort_created")
        payment.pop("_sort_id")

    if total_pending <= 0:
        overall_status = "Fee Cleared"
    elif total_paid > 0:
        overall_status = "Partially Paid"
    else:
        overall_status = "Pending"

    return JsonResponse({
        "has_fee_record": True,
        "total_fee": str(total_fee),
        "paid_amount": str(total_paid),
        "pending_amount": str(total_pending),
        "payable_pending": str(payable_pending),
        "payment_status": overall_status,
        "year_wise_fees": year_wise_fees,
        "payment_history": payment_history,
    })



@login_required
@require_GET
def admin_fee_status(request):
    if not request.user.is_superuser:
        return JsonResponse(
            {"error": "Administrator access required."},
            status=403,
        )

    fee_records = remaining_fee_records()

    total_fee = (
        fee_records.aggregate(total=Sum("total_fee"))["total"]
        or Decimal("0.00")
    )

    # Exclude only system-generated previous-year history.
    # Genuine payments from previous years remain included.
    genuine_confirmed_payments = FeePayment.objects.filter(
        status="CONFIRMED"
    ).exclude(
        reference__startswith="SYSTEM_PREVIOUS_YEAR_CREDIT_"
    )

    total_collection = (
        genuine_confirmed_payments.aggregate(
            total=Sum("amount")
        )["total"]
        or Decimal("0.00")
    )

    pending_fee = Decimal("0.00")
    paid_fee_records = 0
    student_fee_status = {}

    for record in fee_records:
        pending_fee += record.pending_amount

        if record.payment_status == "Paid":
            paid_fee_records += 1

        student_id = record.student_id

        if student_id not in student_fee_status:
            student_fee_status[student_id] = {
                "all_paid": True,
                "record_count": 0,
            }

        student_fee_status[student_id]["record_count"] += 1

        if record.payment_status != "Paid":
            student_fee_status[student_id]["all_paid"] = False

    paid_students = sum(
        1
        for student_data in student_fee_status.values()
        if (
            student_data["record_count"] > 0
            and student_data["all_paid"]
        )
    )

    recent_payments = (
        genuine_confirmed_payments
        .select_related("fee_record__student__user")
        .order_by("-created_at")[:5]
    )

    recent_payment_data = [
        {
            "student_id": payment.fee_record.student.student_id,
            "student_name": (
                payment.fee_record.student.user.get_full_name()
            ),
            "academic_year": payment.fee_record.academic_year,
            "date": payment.payment_date.strftime("%d %b %Y"),
            "amount": str(payment.amount),
            "method": payment_method(payment),
            "status": payment.get_status_display(),
        }
        for payment in recent_payments
    ]

    return JsonResponse({
        "total_fee": str(total_fee),
        "total_collection": str(total_collection),
        "pending_fee": str(pending_fee),
        "paid_students": paid_students,
        "paid_fee_records": paid_fee_records,
        "recent_payments": recent_payment_data,
    })
