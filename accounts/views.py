
import re
import secrets
import time
from django.db.models import Prefetch
from datetime import timedelta, date
from decimal import Decimal, InvalidOperation
from academics.services import generate_previous_semester_marks_for_student
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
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
from notifications.models import Notification
from academics.models import Subject, Timetable
from .forms import (
    RegistrationForm,
    UserProfileUpdateForm,
    StaffProfileUpdateForm,
    AdminProfileUpdateForm,
    ProfileUpdateForm,
    StudentProfilePictureForm,
    StaffProfilePictureForm,
)
from .models import (
    StudentProfile,
    StaffProfile,
    AdminProfile,
    FeeRecord,
    FeePayment,
    ANNUAL_FEE,
    DEPARTMENT_CHOICES,
    YEAR_CHOICES,
)

from .decorators import student_required
from .student_id import generate_student_id
from .academic import get_academic_session_year
from attendance.services import generate_historical_attendance_for_student
from complaints.models import Complaint
from food.models import FoodOrder
from events.models import EventRegistration
from hostel.models import HostelRequest
from notices.models import Notice


User = get_user_model()

PREVIOUS_YEAR_REFERENCE = "SYSTEM_PREVIOUS_YEAR_CREDIT"



def home_view(request):
    if request.user.is_authenticated:

        # Admin / Superuser
        if request.user.is_superuser:
            return redirect("/admin/")

        # Hotel Manager
        if hasattr(request.user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        # Staff
        if hasattr(request.user, "staff_profile"):
            return redirect("staff_dashboard")

        # Other Django staff accounts
        if request.user.is_staff:
            return redirect("/admin/")

        # Student
        if StudentProfile.objects.filter(user=request.user).exists():
            return redirect("dashboard")

        # Unassigned authenticated account
        return redirect("login")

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
        if request.user.is_superuser:
            return redirect("/admin/")

        if StaffProfile.objects.filter(user=request.user).exists():
            return redirect("staff_dashboard")

        if hasattr(request.user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        if request.user.is_staff:
            return redirect("/admin/")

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

                        is_odd_semester = (
                                7 <= registration_date.month <= 11
                                or (
                                        registration_date.month == 12
                                        and registration_date.day <= 15
                                )
                        )

                        if is_odd_semester:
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

                        # Generate previous semester marks.
                        generate_previous_semester_marks_for_student(
                            profile
                        )

                        # Preserve existing fee functionality.
                        create_student_fee_records(
                            profile,
                            registration_date,
                            direct_entry=(selected_year > 1)
                        )

                    # Generate attendance after registration
                    # has successfully committed.
                    try:
                        attendance_result = (
                            generate_historical_attendance_for_student(
                                profile,
                                today=registration_date,
                            )
                        )

                        print(
                            "REGISTRATION ATTENDANCE:",
                            attendance_result
                        )

                    except Exception as attendance_error:
                        print(
                            "ATTENDANCE GENERATION ERROR:",
                            repr(attendance_error)
                        )

                        messages.warning(
                            request,
                            "Your registration was successful, "
                            "but attendance generation could not "
                            "be completed. Please contact the administrator."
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

    return render(
        request,
        "accounts/register.html",
        {"form": form}
    )




def staff_login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect("/admin/")

        if StaffProfile.objects.filter(user=request.user).exists():
            return redirect("staff_dashboard")

        if hasattr(request.user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        if request.user.is_staff:
            return redirect("/admin/")

        return redirect("dashboard")

    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not identifier or not password:
            return render(
                request,
                "accounts/staff_login.html",
                {"error": "Please enter your username/email and password."},
            )

        # Find accounts using either username or email.
        matching_users = {}

        user_by_username = User.objects.filter(
            username__iexact=identifier
        ).first()

        if user_by_username:
            matching_users[user_by_username.pk] = user_by_username

        users_by_email = User.objects.filter(
            email__iexact=identifier
        )

        for matched_user in users_by_email:
            matching_users[matched_user.pk] = matched_user

        # Prevent login if the identifier matches multiple accounts.
        if len(matching_users) > 1:
            return render(
                request,
                "accounts/staff_login.html",
                {
                    "error": (
                        "Multiple accounts match these details. "
                        "Please use your staff username."
                    )
                },
            )

        if not matching_users:
            return render(
                request,
                "accounts/staff_login.html",
                {"error": "Invalid username/email or password."},
            )

        matched_user = next(iter(matching_users.values()))

        # Authenticate using Django's actual username.
        user = authenticate(
            request,
            username=matched_user.username,
            password=password,
        )

        if user is None:
            return render(
                request,
                "accounts/staff_login.html",
                {"error": "Invalid username/email or password."},
            )

        if user.is_superuser:
            return render(
                request,
                "accounts/staff_login.html",
                {"error": "Please use the Admin Login."},
            )

        if hasattr(user, "hotel_manager_profile"):
            return render(
                request,
                "accounts/staff_login.html",
                {"error": "Please use the Hotel Manager Login."},
            )

        staff_profile = StaffProfile.objects.filter(
            user=user
        ).first()

        if not staff_profile:
            return render(
                request,
                "accounts/staff_login.html",
                {
                    "error": (
                        "Staff account not found. "
                        "Please check your credentials."
                    )
                },
            )

        login(request, user)
        return redirect("staff_dashboard")

    return render(request, "accounts/staff_login.html")




def staff_dashboard_view(request):
    if not request.user.is_authenticated:
        return redirect("staff_login")

    if request.user.is_superuser:
        return redirect("/admin/")

    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    if not staff_profile:
        if hasattr(request.user, "hotel_manager_profile"):
            return redirect("hotel_manager_dashboard")

        return redirect("login")

    today = timezone.localdate()
    current_time = timezone.localtime().time()
    department = staff_profile.department

    # --------------------------------------------------
    # CURRENT SEMESTER GROUP
    # July 1 - December 15: odd semesters.
    # December 16 - June 30: even semesters.
    # --------------------------------------------------

    if (today.month == 12 and today.day >= 16) or today.month < 7:
        current_semesters = [2, 4, 6, 8]
    else:
        current_semesters = [1, 3, 5, 7]

    year_semesters = current_semesters

    # --------------------------------------------------
    # DEPARTMENT OVERVIEW
    # --------------------------------------------------

    total_students = StudentProfile.objects.filter(
        department=department,
        graduated=False,
    ).count()

    total_subjects = Subject.objects.filter(
        department=department,
        regulation="R23",
        is_active=True,
    ).count()

    # --------------------------------------------------
    # REGULAR CLASS PERIOD TIMES
    # --------------------------------------------------

    period_times = {
        1: (
            timezone.datetime.strptime("09:00", "%H:%M").time(),
            timezone.datetime.strptime("10:00", "%H:%M").time()
        ),
        2: (
            timezone.datetime.strptime("10:00", "%H:%M").time(),
            timezone.datetime.strptime("11:00", "%H:%M").time()
        ),
        3: (
            timezone.datetime.strptime("11:00", "%H:%M").time(),
            timezone.datetime.strptime("12:00", "%H:%M").time()
        ),
        4: (
            timezone.datetime.strptime("12:00", "%H:%M").time(),
            timezone.datetime.strptime("13:00", "%H:%M").time()
        ),
        5: (
            timezone.datetime.strptime("14:00", "%H:%M").time(),
            timezone.datetime.strptime("15:00", "%H:%M").time()
        ),
        6: (
            timezone.datetime.strptime("15:00", "%H:%M").time(),
            timezone.datetime.strptime("16:00", "%H:%M").time()
        ),
    }

    # --------------------------------------------------
    # TODAY'S TIMETABLE - YEAR WISE
    # --------------------------------------------------

    year_timetable = []

    for year_number, semester_number in enumerate(
        year_semesters,
        start=1,
    ):

        if semester_number == 8:

            timetable_entries = Timetable.objects.filter(
                department=department,
                semester=semester_number,
                timetable_type__in=[
                    "PROJECT",
                    "INTERNSHIP",
                    "OTHER",
                ],
                day=today.weekday(),
            ).select_related(
                "subject"
            ).order_by(
                "start_time",
                "subject__subject_code",
            )

        else:

            timetable_entries = Timetable.objects.filter(
                department=department,
                semester=semester_number,
                timetable_type="CLASS",
                day=today.weekday(),
            ).select_related(
                "subject"
            ).order_by(
                "period",
                "start_time",
            )

        running_classes = []

        for entry in timetable_entries:

            start_time = entry.start_time
            end_time = entry.end_time

            # --------------------------------------------------
            # SEMESTER 8 ACTIVITIES
            # Monday to Saturday, 9 AM to 4 PM only
            # --------------------------------------------------

            if semester_number == 8:

                # Never display activities on Sunday.
                if today.weekday() == 6:
                    continue

                # Display only between 9:00 AM and 4:00 PM.
                dashboard_start = timezone.datetime.strptime(
                    "09:00", "%H:%M"
                ).time()

                dashboard_end = timezone.datetime.strptime(
                    "16:00", "%H:%M"
                ).time()

                if not (dashboard_start <= current_time < dashboard_end):
                    continue

                # Activity details.
                subject_name = (
                    entry.title
                    or (
                        entry.subject.subject_name
                        if entry.subject
                        else "Untitled Activity"
                    )
                )

                subject_code = (
                    entry.subject.subject_code
                    if entry.subject
                    else ""
                )

                period_display = entry.get_timetable_type_display()

                # Activities without configured times are visible
                # only during the dashboard time window.
                if start_time is None and end_time is None:

                    display_start_time = "9:00 AM"
                    display_end_time = "4:00 PM"

                # Skip incomplete activity schedules.
                elif start_time is None or end_time is None:
                    continue

                else:

                    # Also respect the activity's actual schedule.
                    if not (start_time <= current_time < end_time):
                        continue

                    display_start_time = start_time.strftime(
                        "%I:%M %p"
                    )

                    display_end_time = end_time.strftime(
                        "%I:%M %p"
                    )

            # --------------------------------------------------
            # REGULAR SEMESTER CLASSES
            # --------------------------------------------------

            else:

                if start_time is None or end_time is None:

                    period_range = period_times.get(
                        entry.period
                    )

                    if period_range:
                        start_time, end_time = period_range

                if start_time is None or end_time is None:
                    continue

                # Show only currently running regular classes.
                if not (start_time <= current_time < end_time):
                    continue

                subject_name = entry.subject.subject_name
                subject_code = entry.subject.subject_code
                period_display = entry.get_period_display()

                display_start_time = start_time.strftime(
                    "%I:%M %p"
                )

                display_end_time = end_time.strftime(
                    "%I:%M %p"
                )

            # --------------------------------------------------
            # ADD DASHBOARD ENTRY
            # --------------------------------------------------

            running_classes.append({
                "subject_code": subject_code,
                "subject_name": subject_name,
                "period": period_display,
                "start_time": display_start_time,
                "end_time": display_end_time,
            })

        year_timetable.append({
            "year": year_number,
            "semester": semester_number,
            "running_classes": running_classes,
        })

    # --------------------------------------------------
    # DASHBOARD CONTEXT
    # --------------------------------------------------

    context = {
        "staff_profile": staff_profile,
        "department": department,
        "total_students": total_students,
        "total_subjects": total_subjects,
        "current_semesters": current_semesters,
        "year_timetable": year_timetable,
        "today": today,
    }

    return render(
        request,
        "accounts/staff_dashboard.html",
        context,
    )




def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect("/admin/")

        if StaffProfile.objects.filter(user=request.user).exists():
            return redirect("staff_dashboard")

        if request.user.is_staff:
            return redirect("/admin/")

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
                or StaffProfile.objects.filter(user=user).exists()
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
    profile = StudentProfile.objects.filter(
        user=request.user
    ).first()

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

    # GENERAL UNREAD NOTIFICATIONS
    # Timetable notifications are kept separate.
    unread_notifications = Notification.objects.filter(
        recipient=request.user,
        acknowledged_at__isnull=True,
    ).exclude(
        category="TIMETABLE"
    ).order_by("-created_at")

    # SEPARATE TIMETABLE NOTIFICATIONS
    unread_timetable_notifications = Notification.objects.filter(
        recipient=request.user,
        category="TIMETABLE",
        acknowledged_at__isnull=True,
    ).order_by("-created_at")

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

        # GENERAL NOTIFICATIONS POPUP
        "unread_notifications": unread_notifications,
        "unread_notifications_count": unread_notifications.count(),

        # SEPARATE TIMETABLE POPUP
        "unread_timetable_notifications": unread_timetable_notifications,
        "unread_timetable_notifications_count": (
            unread_timetable_notifications.count()
        ),
    }

    return render(
        request,
        "accounts/dashboard.html",
        context
    )





@login_required
def profile_view(request):
    user = request.user

    staff_profile = StaffProfile.objects.filter(user=user).first()
    student_profile = StudentProfile.objects.filter(user=user).first()

    # Identify account role.
    if user.is_superuser or (user.is_staff and not staff_profile):
        role = "Admin"
        profile, _ = AdminProfile.objects.get_or_create(user=user)

    elif staff_profile:
        role = "Staff"
        profile = staff_profile

    elif student_profile:
        role = "Student"
        profile = student_profile

    elif hasattr(user, "hotel_manager_profile"):
        return redirect("hotel_manager_dashboard")

    else:
        messages.error(request, "Your profile is not available.")
        return redirect("home")

    # ADMIN: Can update all permitted profile information.
    if role == "Admin":

        if request.method == "POST":
            user_form = UserProfileUpdateForm(
                request.POST,
                instance=user
            )

            form = AdminProfileUpdateForm(
                request.POST,
                request.FILES,
                instance=profile
            )

            if user_form.is_valid() and form.is_valid():
                user_form.save()
                form.save()

                messages.success(
                    request,
                    "Profile updated successfully."
                )
                return redirect("profile")

        else:
            user_form = UserProfileUpdateForm(instance=user)
            form = AdminProfileUpdateForm(instance=profile)

        return render(
            request,
            "accounts/profile.html",
            {
                "profile": profile,
                "user_form": user_form,
                "form": form,
                "role": role,
                "can_update": True,
                "can_update_picture": True,
            }
        )

    # STUDENT: Can update only their profile picture.
    elif role == "Student":

        if request.method == "POST":
            form = StudentProfilePictureForm(
                request.POST,
                request.FILES,
                instance=profile
            )

            if form.is_valid():
                if request.FILES.get("profile_image"):
                    form.save()

                    messages.success(
                        request,
                        "Profile picture updated successfully."
                    )
                    return redirect("profile")
                else:
                    messages.error(
                        request,
                        "Please select a profile picture."
                    )

        else:
            form = StudentProfilePictureForm(instance=profile)

        return render(
            request,
            "accounts/profile.html",
            {
                "profile": profile,
                "role": role,
                "can_update": False,
                "can_update_picture": True,
                "form": form,
            }
        )

    # STAFF: Can update only their profile picture.
    else:

        if request.method == "POST":
            form = StaffProfilePictureForm(
                request.POST,
                request.FILES,
                instance=profile
            )

            if form.is_valid():
                if request.FILES.get("profile_image"):
                    form.save()

                    messages.success(
                        request,
                        "Profile picture updated successfully."
                    )
                    return redirect("profile")
                else:
                    messages.error(
                        request,
                        "Please select a profile picture."
                    )

        else:
            form = StaffProfilePictureForm(instance=profile)

        return render(
            request,
            "accounts/profile.html",
            {
                "profile": profile,
                "role": role,
                "can_update": False,
                "can_update_picture": True,
                "form": form,
            }
        )





from django.db.models import Q, Count


@login_required
def staff_student_profiles(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    # Permission check
    if not staff_profile and not is_admin:
        messages.error(
            request,
            "You are not authorized to view student profiles."
        )
        return redirect("dashboard")

    # Base student queryset
    students = StudentProfile.objects.select_related(
        "user"
    ).all()

    # Department selection
    if is_admin:
        departments = list(
            StudentProfile.objects.values_list(
                "department",
                flat=True
            ).distinct().order_by("department")
        )

        selected_department = request.GET.get(
            "department", ""
        )

        if selected_department:
            if selected_department in departments:
                students = students.filter(
                    department=selected_department
                )
            else:
                selected_department = ""

    else:
        selected_department = staff_profile.department
        departments = [staff_profile.department]

        students = students.filter(
            department=staff_profile.department
        )

    # Department display name
    department_names = dict(DEPARTMENT_CHOICES)

    department_title = department_names.get(
        selected_department,
        selected_department
    )

    # Selected academic year
    selected_year = request.GET.get("year", "")

    # --------------------------------------------------
    # SECOND PAGE: STUDENT PROFILES
    # --------------------------------------------------

    if selected_year:
        try:
            year_number = int(selected_year)
        except (TypeError, ValueError):
            year_number = 0

        if year_number not in range(1, 5):
            selected_year = ""

        else:
            year_students = students.filter(
                year=year_number
            )

            # Search students
            search_query = request.GET.get(
                "q", ""
            ).strip()

            if search_query:
                year_students = year_students.filter(
                    Q(student_id__icontains=search_query)
                    | Q(user__first_name__icontains=search_query)
                    | Q(user__last_name__icontains=search_query)
                    | Q(user__username__icontains=search_query)
                    | Q(user__email__icontains=search_query)
                    | Q(phone__icontains=search_query)
                )

            year_students = year_students.order_by(
                "user__first_name",
                "user__last_name",
                "user__username"
            )

            return render(
                request,
                "accounts/staff_student_profiles/student_list.html",
                {
                    "students": year_students,
                    "departments": departments,
                    "selected_department": selected_department,
                    "department_title": department_title,
                    "selected_year": year_number,
                    "year_name": dict(YEAR_CHOICES).get(
                        year_number,
                        ""
                    ),
                    "search_query": search_query,
                    "total_students": students.filter(
                        year=year_number
                    ).count(),
                    "result_count": year_students.count(),
                    "is_admin": is_admin,
                }
            )

    # --------------------------------------------------
    # FIRST PAGE: YEAR SELECTION AND STUDENT COUNTS
    # --------------------------------------------------

    year_counts = students.values(
        "year"
    ).annotate(
        total=Count("id")
    )

    counts_by_year = {
        item["year"]: item["total"]
        for item in year_counts
    }

    year_cards = []

    for year_number, year_name in YEAR_CHOICES:
        year_cards.append({
            "number": year_number,
            "name": year_name,
            "count": counts_by_year.get(
                year_number, 0
            ),
        })

    return render(
        request,
        "accounts/staff_student_profiles/department_year.html",
        {
            "departments": departments,
            "selected_department": selected_department,
            "department_title": department_title,
            "year_cards": year_cards,
            "total_students": students.count(),
            "is_admin": is_admin,
        }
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