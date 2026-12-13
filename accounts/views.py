
import re
import secrets
import time
from django.db.models import Prefetch
from datetime import timedelta, date
from decimal import Decimal, InvalidOperation
from academics.services import generate_previous_semester_marks_for_student
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegistrationForm, ProfileUpdateForm
from .models import (
    StudentProfile,
    FeeRecord,
    FeePayment,
    ANNUAL_FEE,
)

from .decorators import student_required
from .student_id import generate_student_id
from .academic import get_academic_session_year

from complaints.models import Complaint
from food.models import FoodOrder
from events.models import EventRegistration
from hostel.models import HostelRequest
from notices.models import Notice


User = get_user_model()

PREVIOUS_YEAR_REFERENCE = "SYSTEM_PREVIOUS_YEAR_CREDIT"


def home_view(request):
    return render(request, "home.html")


def create_username(first_name, last_name):
    base = f"{first_name.strip().lower()}.{last_name.strip().lower()}"
    base = "".join(c for c in base if c.isalnum() or c == ".")

    username = base
    counter = 1

    while User.objects.filter(username=username).exists():
        username = f"{base}{counter}"
        counter += 1

    return username





def create_student_fee_records(
    profile,
    registration_date=None,
    direct_entry=False
):
    """
    Create previous, current and future fee records.

    Historical payments are generated only for direct-entry students.
    June 25-30 registration has a June 30 due date.
    June 30 registration gets a confirmed system-generated demo payment.
    Existing fee and payment records are protected.
    """

    registration_date = (
        registration_date
        or profile.created_at.date()
    )

    # PREVIOUS ACADEMIC YEARS
    if direct_entry:
        for course_year in range(1, profile.year):
            academic_start_year = (
                profile.admission_year + course_year - 1
            )

            historical_payment_date = date(
                academic_start_year + 1,
                6,
                30,
            )

            fee_record, _ = FeeRecord.objects.get_or_create(
                student=profile,
                academic_year=course_year,
                defaults={
                    "total_fee": ANNUAL_FEE,
                },
            )

            reference = (
                f"{PREVIOUS_YEAR_REFERENCE}_"
                f"{profile.student_id}_YEAR_{course_year}"
            )

            existing_history = FeePayment.objects.filter(
                fee_record=fee_record,
                reference=reference,
            ).first()

            # Protect existing historical payment records.
            if existing_history:
                continue

            confirmed_amount = (
                FeePayment.objects.filter(
                    fee_record=fee_record,
                    status="CONFIRMED",
                ).aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            )

            remaining = max(
                fee_record.total_fee - confirmed_amount,
                Decimal("0.00"),
            )

            if remaining > 0:
                FeePayment.objects.create(
                    fee_record=fee_record,
                    amount=remaining,
                    payment_method="ONLINE_DEMO",
                    status="CONFIRMED",
                    payment_date=historical_payment_date,
                    reference=reference,
                    notes=(
                        "System-generated previous academic year "
                        "paid history. Not an actual money collection."
                    ),
                )

    # CURRENT AND FUTURE ACADEMIC YEARS
    for course_year in range(profile.year, 5):
        academic_start_year = (
            profile.admission_year + course_year - 1
        )

        if course_year == profile.year:
            if registration_date.month == 6 and 25 <= registration_date.day <= 30:
                due_date = date(
                    registration_date.year,
                    6,
                    30,
                )
            else:
                due_date = registration_date + timedelta(days=5)
        else:
            due_date = date(
                academic_start_year,
                7,
                6,
            )

        fee_record, _ = FeeRecord.objects.get_or_create(
            student=profile,
            academic_year=course_year,
            defaults={
                "total_fee": ANNUAL_FEE,
                "due_date": due_date,
            },
        )

        # Fill a missing due date without overwriting an existing one.
        if fee_record.due_date is None:
            fee_record.due_date = due_date
            fee_record.save(update_fields=["due_date"])

        # June 30 registration: create a confirmed demo payment.
        if (
            course_year == profile.year
            and registration_date.month == 6
            and registration_date.day == 30
        ):
            june30_reference = (
                f"SYSTEM_JUNE30_REGISTRATION_"
                f"{profile.student_id}_YEAR_{course_year}"
            )

            existing_payment = FeePayment.objects.filter(
                fee_record=fee_record,
                reference=june30_reference,
            ).exists()

            if not existing_payment:
                confirmed_amount = (
                    FeePayment.objects.filter(
                        fee_record=fee_record,
                        status="CONFIRMED",
                    ).aggregate(
                        total=Sum("amount")
                    )["total"]
                    or Decimal("0.00")
                )

                remaining = max(
                    fee_record.total_fee - confirmed_amount,
                    Decimal("0.00"),
                )

                if remaining > 0:
                    FeePayment.objects.create(
                        fee_record=fee_record,
                        amount=remaining,
                        payment_method="ONLINE_DEMO",
                        status="CONFIRMED",
                        payment_date=registration_date,
                        reference=june30_reference,
                        notes=(
                            "System-generated June 30 registration "
                            "demo payment. Not an actual money collection."
                        ),
                    )




def get_student_fee_records(profile):
    """
    Return all academic years with payment history
    ordered from oldest payment date to newest.
    """

    return (
        FeeRecord.objects
        .filter(student=profile)
        .prefetch_related(
            Prefetch(
                "payments",
                queryset=FeePayment.objects.order_by(
                    "payment_date",
                    "created_at",
                    "id"
                )
            )
        )
        .order_by("academic_year")
    )

def register_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect("admin_dashboard")

        if hasattr(request.user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        return redirect("dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)

        if form.is_valid():
            data = form.cleaned_data

            user_for_validation = User(
                username=create_username(
                    data["first_name"],
                    data["last_name"]
                ),
                first_name=data["first_name"],
                last_name=data["last_name"],
                email=data["email"],
            )

            try:
                validate_password(
                    data["password"],
                    user_for_validation
                )
            except ValidationError as error:
                for error_message in error.messages:
                    form.add_error("password", error_message)

            if form.is_valid():
                session_year = get_academic_session_year()
                selected_year = int(data["year"])
                admission_year = session_year - selected_year + 1

                try:
                    with transaction.atomic():
                        username = create_username(
                            data["first_name"],
                            data["last_name"]
                        )

                        student_id = generate_student_id(
                            admission_year,
                            data["department"]
                        )

                        user = User.objects.create_user(
                            username=username,
                            first_name=data["first_name"].strip(),
                            last_name=data["last_name"].strip(),
                            email=data["email"],
                            password=data["password"]
                        )

                        profile = StudentProfile.objects.create(
                            user=user,
                            student_id=student_id,
                            department=data["department"],
                            admission_year=admission_year,
                            year=selected_year,
                            phone=data["phone"]
                        )

                        from academics.models import StudentAcademicRecord

                        registration_date = timezone.localdate()

                        if 7 <= registration_date.month <= 12:
                            semester_mapping = {
                                1: 1,
                                2: 3,
                                3: 5,
                                4: 7,
                            }
                        else:
                            semester_mapping = {
                                1: 2,
                                2: 4,
                                3: 6,
                                4: 8,
                            }

                        StudentAcademicRecord.objects.create(
                            student=profile,
                            current_semester=semester_mapping[selected_year],
                        )

                        generate_previous_semester_marks_for_student(profile)

                        create_student_fee_records(
                            profile,
                            registration_date,
                            direct_entry=(selected_year > 1)
                        )

                    return render(
                        request,
                        "accounts/register.html",
                        {
                            "form": RegistrationForm(),
                            "registration_success": True,
                            "registered_user": user,
                            "registered_profile": profile,
                        }
                    )
                except Exception as error:
                    print("REGISTRATION ERROR:", repr(error))
                    messages.error(
                        request,
                        f"Registration failed: {error}"
                    )
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect("admin_dashboard")

        if hasattr(request.user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        return redirect("dashboard")

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        matching_users = {}

        user_by_username = User.objects.filter(
            username__iexact=identifier
        ).first()

        if user_by_username:
            matching_users[user_by_username.pk] = user_by_username

        for user in User.objects.filter(email__iexact=identifier):
            matching_users[user.pk] = user

        profile_by_student_id = StudentProfile.objects.filter(
            student_id__iexact=identifier
        ).select_related("user").first()

        if profile_by_student_id:
            matching_users[profile_by_student_id.user_id] = (
                profile_by_student_id.user
            )

        name_parts = identifier.split()

        if len(name_parts) >= 2:
            first_name = name_parts[0]
            last_name = " ".join(name_parts[1:])

            named_users = User.objects.filter(
                first_name__iexact=first_name,
                last_name__iexact=last_name,
                student_profile__isnull=False
            )

            for user in named_users:
                matching_users[user.pk] = user

        if len(matching_users) > 1:
            return render(
                request,
                "accounts/login.html",
                {
                    "error": (
                        "More than one account matches these details. "
                        "Please use your Student ID, username or email."
                    )
                }
            )

        user = None

        if matching_users:
            matched_user = next(iter(matching_users.values()))

            user = authenticate(
                request,
                username=matched_user.username,
                password=password
            )

        if user is not None:
            if (
                user.is_staff
                or user.is_superuser
                or hasattr(user, "hotel_manager_profile")
            ):
                return render(
                    request,
                    "accounts/login.html",
                    {"error": "Please use your designated login portal."}
                )

            if not StudentProfile.objects.filter(user=user).exists():
                return render(
                    request,
                    "accounts/login.html",
                    {"error": "Student account not found."}
                )

            login(request, user)
            return redirect("dashboard")

        return render(
            request,
            "accounts/login.html",
            {
                "error": (
                    "Invalid username, student name, "
                    "Student ID, email or password."
                )
            }
        )

    return render(request, "accounts/login.html")


@student_required
def dashboard(request):
    profile = StudentProfile.objects.filter(user=request.user).first()

    complaints = Complaint.objects.filter(
        student=request.user
    ).order_by("-created_at")

    orders = FoodOrder.objects.filter(
        student=request.user
    ).order_by("-ordered_at")

    registrations = EventRegistration.objects.filter(
        student=request.user
    ).select_related("event").order_by("event__event_date")

    hostel_requests = HostelRequest.objects.filter(
        student=request.user
    ).order_by("-created_at")

    notices = Notice.objects.filter(
        is_active=True
    ).order_by("-created_at")[:5]

    fee_records = []
    current_fee_record = None
    overdue_fee = False

    if profile:
        fee_records = get_student_fee_records(profile)

        current_fee_record = fee_records.filter(
            academic_year=profile.year
        ).first()

        if current_fee_record:
            overdue_fee = (
                current_fee_record.pending_amount > 0
                and current_fee_record.due_date is not None
                and current_fee_record.due_date < timezone.localdate()
            )

    context = {
        "profile": profile,
        "complaints_count": complaints.count(),
        "food_orders_count": orders.count(),
        "events_count": registrations.count(),
        "hostel_requests_count": hostel_requests.count(),
        "recent_complaints": complaints[:3],
        "recent_orders": orders[:3],
        "upcoming_events": registrations[:3],
        "recent_hostel_requests": hostel_requests[:3],
        "notices": notices,
        "fee_record": current_fee_record,
        "current_fee_record": current_fee_record,
        "fee_records": fee_records,
        "overdue_fee": overdue_fee,
    }

    return render(request, "accounts/dashboard.html", context)


@student_required
def profile_view(request):
    profile = StudentProfile.objects.filter(user=request.user).first()

    if not profile:
        messages.error(request, "Your student profile is not available.")
        return redirect("dashboard")

    if request.method == "POST":
        form = ProfileUpdateForm(
            request.POST,
            request.FILES,
            instance=profile
        )

        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")

    else:
        form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        "accounts/profile.html",
        {"profile": profile, "form": form}
    )



@student_required
def my_fees(request):
    profile = StudentProfile.objects.filter(user=request.user).first()

    if not profile:
        messages.error(request, "Student profile not found.")
        return redirect("dashboard")

    # Get all four academic years.
    all_fee_records = get_student_fee_records(profile)

    # Only current and future years are payable.
    payable_fee_records = all_fee_records.filter(
        academic_year__gte=profile.year
    )

    # Overall summary: entire four-year course.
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

    # Payment limit: current and future years only.
    payable_pending = sum(
        (record.pending_amount for record in payable_fee_records),
        Decimal("0.00")
    )

    payments = (
        FeePayment.objects
        .filter(fee_record__student=profile)
        .select_related("fee_record")
        .order_by("-payment_date", "-created_at")
    )

    return render(
        request,
        "accounts/my_fees.html",
        {
            "fee_records": all_fee_records,
            "payable_fee_records": payable_fee_records,
            "fee_record": all_fee_records.filter(
                academic_year=profile.year
            ).first(),
            "payments": payments,
            "total_fee": total_fee,
            "total_paid": total_paid,
            "total_pending": total_pending,
            "payable_pending": payable_pending,
        }
    )



@student_required
@require_POST
def demo_fee_payment(request):
    profile = StudentProfile.objects.filter(user=request.user).first()

    if not profile:
        messages.error(request, "Student profile not found.")
        return redirect("dashboard")

    try:
        amount = Decimal(
            request.POST.get("amount", "").strip()
        )

    except (InvalidOperation, AttributeError):
        messages.error(request, "Please enter a valid payment amount.")
        return redirect("my_fees")

    if not amount.is_finite() or amount <= 0:
        messages.error(
            request,
            "Payment amount must be greater than zero."
        )
        return redirect("my_fees")

    if amount.as_tuple().exponent < -2:
        messages.error(
            request,
            "Payment amount can have at most two decimal places."
        )
        return redirect("my_fees")

    with transaction.atomic():
        locked_profile = (
            StudentProfile.objects
            .select_for_update()
            .get(pk=profile.pk)
        )

        create_student_fee_records(locked_profile)

        fee_records = list(
            FeeRecord.objects
            .select_for_update()
            .filter(
                student=locked_profile,
                academic_year__gte=locked_profile.year,
            )
            .order_by("academic_year")
        )

        total_pending = sum(
            (record.pending_amount for record in fee_records),
            Decimal("0.00")
        )

        if amount > total_pending:
            messages.error(
                request,
                "Payment cannot exceed your total remaining course fee."
            )
            return redirect("my_fees")

        remaining_amount = amount

        for fee_record in fee_records:
            if remaining_amount <= 0:
                break

            pending = fee_record.pending_amount

            if pending <= 0:
                continue

            allocated_amount = min(
                remaining_amount,
                pending
            )

            payment = FeePayment(
                fee_record=fee_record,
                amount=allocated_amount,
                payment_method="ONLINE_DEMO",
                notes="Demo online payment",
            )

            try:
                payment.save()

            except ValidationError as error:
                messages.error(
                    request,
                    " ".join(error.messages)
                )
                return redirect("my_fees")

            remaining_amount -= allocated_amount

    messages.success(
        request,
        "Demo payment recorded successfully. "
        "No real money was transferred."
    )

    return redirect("my_fees")


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


def forgot_password_view(request):
    session_key = "password_reset_data"

    if request.method == "GET":
        request.session.pop(session_key, None)

    if request.method == "POST":
        action = request.POST.get("action")
        reset_data = request.session.get(session_key)

        if action == "send_otp":
            phone = request.POST.get("phone", "").strip()

            if not re.fullmatch(r"[6-9]\d{9}", phone):
                messages.error(
                    request,
                    "Enter a valid 10-digit mobile number."
                )
                return render(
                    request,
                    "accounts/forgot_password.html"
                )

            profiles = (
                StudentProfile.objects
                .filter(phone=phone)
                .select_related("user")
            )

            if profiles.count() != 1:
                messages.error(
                    request,
                    "No unique student account was found for this mobile number."
                )
                return render(
                    request,
                    "accounts/forgot_password.html"
                )

            if not settings.DEBUG:
                messages.error(
                    request,
                    "OTP delivery is not configured. Please contact the administrator."
                )
                return render(
                    request,
                    "accounts/forgot_password.html"
                )

            profile = profiles.first()
            otp = str(secrets.randbelow(900000) + 100000)

            request.session[session_key] = {
                "user_id": profile.user_id,
                "phone": phone,
                "otp_hash": make_password(otp),
                "expires_at": time.time() + 300,
                "attempts": 0,
                "verified": False,
            }

            return render(
                request,
                "accounts/forgot_password.html",
                {
                    "otp_sent": True,
                    "demo_otp": otp,
                    "phone": phone,
                },
            )

        if not reset_data:
            messages.error(request, "Please generate a new OTP.")
            return render(
                request,
                "accounts/forgot_password.html"
            )

        if time.time() > reset_data.get("expires_at", 0):
            request.session.pop(session_key, None)

            messages.error(
                request,
                "OTP expired. Please generate a new OTP."
            )

            return render(
                request,
                "accounts/forgot_password.html"
            )

        if action == "verify_otp":
            if reset_data.get("attempts", 0) >= 5:
                request.session.pop(session_key, None)

                messages.error(
                    request,
                    "Too many attempts. Generate a new OTP."
                )

                return render(
                    request,
                    "accounts/forgot_password.html"
                )

            entered_otp = request.POST.get("otp", "").strip()
            reset_data["attempts"] += 1

            if check_password(entered_otp, reset_data["otp_hash"]):
                reset_data["verified"] = True
                request.session[session_key] = reset_data

                return render(
                    request,
                    "accounts/forgot_password.html",
                    {
                        "otp_sent": True,
                        "verified": True,
                        "phone": reset_data["phone"],
                    },
                )

            request.session[session_key] = reset_data

            messages.error(
                request,
                "Incorrect OTP. Please try again."
            )

            return render(
                request,
                "accounts/forgot_password.html",
                {
                    "otp_sent": True,
                    "phone": reset_data["phone"],
                },
            )

        if action == "reset_password":
            if not reset_data.get("verified"):
                messages.error(
                    request,
                    "Please verify your OTP first."
                )

                return render(
                    request,
                    "accounts/forgot_password.html"
                )

            password = request.POST.get("password", "")
            confirm_password = request.POST.get("confirm_password", "")

            if password != confirm_password:
                messages.error(request, "Passwords do not match.")

                return render(
                    request,
                    "accounts/forgot_password.html",
                    {
                        "otp_sent": True,
                        "verified": True,
                        "phone": reset_data["phone"],
                    },
                )

            try:
                user = User.objects.get(pk=reset_data["user_id"])
                validate_password(password, user)

            except User.DoesNotExist:
                request.session.pop(session_key, None)

                messages.error(request, "Account not found.")

                return render(
                    request,
                    "accounts/forgot_password.html"
                )

            except ValidationError as error:
                for error_message in error.messages:
                    messages.error(request, error_message)

                return render(
                    request,
                    "accounts/forgot_password.html",
                    {
                        "otp_sent": True,
                        "verified": True,
                        "phone": reset_data["phone"],
                    },
                )

            user.set_password(password)
            user.save(update_fields=["password"])

            request.session.pop(session_key, None)

            messages.success(
                request,
                "Password changed successfully. Please log in."
            )

            return redirect("login")

    reset_data = request.session.get(session_key, {})

    return render(
        request,
        "accounts/forgot_password.html",
        {
            "otp_sent": bool(reset_data),
            "verified": reset_data.get("verified", False),
            "phone": reset_data.get("phone", ""),
        }
    )
