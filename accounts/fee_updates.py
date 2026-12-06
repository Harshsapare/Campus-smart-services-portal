
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .decorators import student_required
from .models import StudentProfile, FeeRecord, FeePayment


def payment_method(payment):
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

    fee_record = (
        FeeRecord.objects
        .filter(student=profile)
        .prefetch_related("payments")
        .first()
    )

    if not fee_record:
        return JsonResponse({
            "has_fee_record": False,
            "message": "Fee details have not been assigned.",
        })

    payments = fee_record.payments.all().order_by(
        "-payment_date",
        "-created_at",
    )

    payment_history = [
        {
            "date": payment.payment_date.strftime("%d %b %Y"),
            "amount": str(payment.amount),
            "method": payment_method(payment),
            "reference": payment.reference or "—",
        }
        for payment in payments
    ]

    return JsonResponse({
        "has_fee_record": True,
        "total_fee": str(fee_record.total_fee),
        "paid_amount": str(fee_record.paid_amount),
        "pending_amount": str(fee_record.pending_amount),
        "payment_status": fee_record.payment_status,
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

    fee_records = FeeRecord.objects.prefetch_related("payments")

    total_fee = (
        FeeRecord.objects.aggregate(total=Sum("total_fee"))["total"]
        or Decimal("0.00")
    )

    total_collection = (
        FeePayment.objects.aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    pending_fee = Decimal("0.00")
    paid_students = 0

    for fee_record in fee_records:
        pending_fee += fee_record.pending_amount

        if fee_record.payment_status == "Paid":
            paid_students += 1

    recent_payments = (
        FeePayment.objects
        .select_related("fee_record__student__user")
        .order_by("-created_at")[:5]
    )

    recent_payment_data = [
        {
            "student_id": payment.fee_record.student.student_id,
            "date": payment.payment_date.strftime("%d %b %Y"),
            "amount": str(payment.amount),
            "method": payment_method(payment),
        }
        for payment in recent_payments
    ]

    return JsonResponse({
        "total_fee": str(total_fee),
        "total_collection": str(total_collection),
        "pending_fee": str(pending_fee),
        "paid_students": paid_students,
        "recent_payments": recent_payment_data,
    })
