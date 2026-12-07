
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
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

    fee_records = (
        FeeRecord.objects
        .filter(student=profile)
        .prefetch_related("payments")
        .order_by("academic_year")
    )

    if not fee_records.exists():
        return JsonResponse({
            "has_fee_record": False,
            "message": "Fee details have not been assigned.",
        })

    total_fee = Decimal("0.00")
    total_paid = Decimal("0.00")
    total_pending = Decimal("0.00")
    year_wise_fees = []
    payment_history = []

    for record in fee_records:
        paid = record.paid_amount
        pending = record.pending_amount

        total_fee += record.total_fee
        total_paid += paid
        total_pending += pending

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
                "academic_year": record.academic_year,
                "academic_year_name": record.academic_year_name,
                "amount": str(payment.amount),
                "method": payment_method(payment),
                "status": payment.status,
                "reference": payment.reference or "—",
            })

    payment_history.sort(
        key=lambda item: item["date"],
        reverse=True
    )

    if total_pending <= 0:
        overall_status = "Paid"
    elif total_paid > 0:
        overall_status = "Partially Paid"
    else:
        overall_status = "Pending"

    return JsonResponse({
        "has_fee_record": True,
        "total_fee": str(total_fee),
        "paid_amount": str(total_paid),
        "pending_amount": str(total_pending),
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

    fee_records = (
        FeeRecord.objects
        .prefetch_related("payments")
    )

    total_fee = (
        FeeRecord.objects.aggregate(
            total=Sum("total_fee")
        )["total"]
        or Decimal("0.00")
    )

    total_collection = (
        FeePayment.objects
        .filter(status="CONFIRMED")
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    pending_fee = Decimal("0.00")
    paid_fee_records = 0

    for record in fee_records:
        pending_fee += record.pending_amount

        if record.payment_status == "Paid":
            paid_fee_records += 1

    student_ids = (
        FeeRecord.objects
        .values_list("student_id", flat=True)
        .distinct()
    )

    paid_students = 0

    for student_id in student_ids:
        student_records = list(
            fee_records.filter(student_id=student_id)
        )

        if student_records and all(
            record.payment_status == "Paid"
            for record in student_records
        ):
            paid_students += 1

    recent_payments = (
        FeePayment.objects
        .filter(status="CONFIRMED")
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
            "status": payment.status,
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
