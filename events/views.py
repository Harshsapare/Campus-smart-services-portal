
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, redirect, render, reverse
from accounts.models import (
    StaffProfile,
    StudentProfile,
    DEPARTMENT_CHOICES,
)
from accounts.decorators import student_required

from .models import (
    Event,
    EventRegistration,
    CAMPUS_LOCATION_CHOICES,
)


def get_publisher_role(user):
    if user.is_superuser:
        return "admin", None

    staff_profile = StaffProfile.objects.filter(user=user).first()

    if staff_profile:
        return "staff", staff_profile

    if user.is_staff:
        return "admin", None

    return None, None


def publisher_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("staff_login")

        role, profile = get_publisher_role(request.user)

        if role not in ("staff", "admin"):
            return redirect("login")

        request.publisher_role = role
        request.publisher_profile = profile

        return view_func(request, *args, **kwargs)

    wrapper.__name__ = view_func.__name__
    return login_required(wrapper)


def visible_events_for_student(user):
    student = StudentProfile.objects.filter(user=user).first()

    if not student:
        return Event.objects.none()

    return Event.objects.filter(
        event_date__gte=timezone.now()
    ).filter(
        models_visibility_filter(student.department)
    )


def models_visibility_filter(department):
    return Q(audience="ALL") | Q(
        audience="DEPARTMENT",
        department=department,
    )


# --------------------------------------------------
# STUDENT EVENT PAGES
# --------------------------------------------------

@student_required
def event_list(request):
    events = (
        visible_events_for_student(request.user)
        .order_by("event_date")
    )

    event_data = []

    for event in events:
        event_data.append({
            "event": event,
            "registered_count": event.registered_count,
            "seats_remaining": event.available_seats,
            "is_full": event.is_full,
        })

    return render(
        request,
        "events/student_events/event_list.html",
        {"event_data": event_data},
    )


@student_required
def event_detail(request, event_id):
    student = StudentProfile.objects.get(user=request.user)

    event = get_object_or_404(
        Event.objects.filter(
            models_visibility_filter(student.department)
        ),
        id=event_id,
    )

    registered = EventRegistration.objects.filter(
        event=event,
        student=request.user,
    ).exists()

    source = request.GET.get("from", "events")

    if source not in ("events", "my-events"):
        source = "events"

    return render(
        request,
        "events/student_events/event_detail.html",
        {
            "event": event,
            "registered": registered,
            "registration_count": event.registered_count,
            "seats_remaining": event.available_seats,
            "is_full": event.is_full,
            "source": source,
        },
    )


@student_required
@require_POST
def register_event(request, event_id):
    student = StudentProfile.objects.get(user=request.user)

    source = request.POST.get("source", "events")

    if source not in ("events", "my-events"):
        source = "events"

    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().get(
                id=event_id
            )

            if not (
                event.audience == "ALL"
                or (
                    event.audience == "DEPARTMENT"
                    and event.department == student.department
                )
            ):
                messages.error(
                    request,
                    "This event is not available to your department."
                )

            elif event.event_date < timezone.now():
                messages.error(
                    request,
                    "Registration for past events is closed."
                )

            elif EventRegistration.objects.filter(
                event=event,
                student=request.user,
            ).exists():
                messages.info(
                    request,
                    "You are already registered for this event."
                )

            elif event.registrations.count() >= event.capacity:
                messages.error(
                    request,
                    "Sorry, this event is full."
                )

            else:
                EventRegistration.objects.create(
                    event=event,
                    student=request.user,
                )

                messages.success(
                    request,
                    "Event registration successful."
                )

    except Event.DoesNotExist:
        messages.error(request, "Event not found.")

    except IntegrityError:
        messages.info(
            request,
            "You are already registered for this event."
        )

    return redirect(
        f"{reverse('event_detail', args=[event_id])}?from={source}"
    )


@student_required
def my_events(request):
    registrations = (
        EventRegistration.objects
        .filter(
            student=request.user,
            event__in=visible_events_for_student(request.user),
        )
        .select_related("event")
        .order_by("event__event_date")
    )

    return render(
        request,
        "events/student_event_registrations/my_events.html",
        {"registrations": registrations},
    )


# --------------------------------------------------
# STAFF AND ADMIN EVENT MANAGEMENT
# --------------------------------------------------

@publisher_required
def manage_events(request):
    if request.publisher_role == "admin":
        events = Event.objects.all()

    else:
        department = request.publisher_profile.department

        events = Event.objects.filter(
            Q(created_by=request.user) |
            Q(audience="ALL") |
            Q(
                audience="DEPARTMENT",
                department=department,
            )
        ).distinct()

    return render(
        request,
        "events/staff_events/manage_events.html",
        {
            "events": events.order_by("-created_at"),
            "publisher_role": request.publisher_role,
        },
    )


@publisher_required
def create_event(request):
    role = request.publisher_role
    profile = request.publisher_profile

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        location = request.POST.get("location", "").strip()
        event_date = request.POST.get("event_date", "").strip()
        audience = request.POST.get("audience", "ALL")
        capacity = request.POST.get("capacity", "100")

        department = request.POST.get("department", "").strip()

        if role == "staff":
            department = (
                profile.department
                if audience == "DEPARTMENT"
                else ""
            )

        try:
            capacity = int(capacity)

            if not title or not description or not location or not event_date:
                raise ValueError("Please fill in all required fields.")

            if location not in dict(CAMPUS_LOCATION_CHOICES):
                raise ValueError("Please select a valid campus location.")

            if audience not in ("ALL", "DEPARTMENT"):
                raise ValueError("Invalid audience selection.")

            if audience == "DEPARTMENT":
                valid_departments = dict(DEPARTMENT_CHOICES)

                if department not in valid_departments:
                    raise ValueError("Please select a valid department.")
            else:
                department = None

            if capacity < 1:
                raise ValueError("Capacity must be at least 1.")

            event = Event(
                title=title,
                description=description,
                location=location,
                event_date=event_date,
                capacity=capacity,
                audience=audience,
                department=department,
                created_by=request.user,
            )

            event.full_clean()
            event.save()

            messages.success(request, "Event created successfully.")
            return redirect("manage_events")

        except (ValueError, ValidationError) as error:
            messages.error(request, str(error))

    return render(
        request,
        "events/staff_events/event_form.html",
        {
            "action": "Create",
            "event": None,
            "role": role,
            "staff_department": profile.department if profile else "",
            "departments": DEPARTMENT_CHOICES,
            "locations": CAMPUS_LOCATION_CHOICES,
        },
    )


@publisher_required
def edit_event(request, event_id):
    event = get_object_or_404(Event, id=event_id)

    if (
        request.publisher_role == "staff"
        and event.created_by_id != request.user.id
    ):
        messages.error(
            request,
            "You can edit only events you created."
        )
        return redirect("manage_events")

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        location = request.POST.get("location", "").strip()
        event_date = request.POST.get("event_date", "").strip()
        audience = request.POST.get("audience", "ALL")
        capacity = request.POST.get("capacity", "100")

        department = request.POST.get("department", "").strip()

        if request.publisher_role == "staff":
            department = (
                request.publisher_profile.department
                if audience == "DEPARTMENT"
                else ""
            )

        try:
            capacity = int(capacity)

            if not title or not description or not location or not event_date:
                raise ValueError("Please fill in all required fields.")

            if location not in dict(CAMPUS_LOCATION_CHOICES):
                raise ValueError("Please select a valid campus location.")

            if audience not in ("ALL", "DEPARTMENT"):
                raise ValueError("Invalid audience selection.")

            if audience == "DEPARTMENT":
                if department not in dict(DEPARTMENT_CHOICES):
                    raise ValueError("Please select a valid department.")
            else:
                department = None

            if capacity < event.registered_count:
                raise ValueError(
                    "Capacity cannot be less than the current registrations."
                )

            if capacity < 1:
                raise ValueError("Capacity must be at least 1.")

            event.title = title
            event.description = description
            event.location = location
            event.event_date = event_date
            event.capacity = capacity
            event.audience = audience
            event.department = department

            event.full_clean()
            event.save()

            messages.success(request, "Event updated successfully.")
            return redirect("manage_events")

        except (ValueError, ValidationError) as error:
            messages.error(request, str(error))

    return render(
        request,
        "events/staff_events/event_form.html",
        {
            "action": "Update",
            "event": event,
            "role": request.publisher_role,
            "staff_department": (
                request.publisher_profile.department
                if request.publisher_profile else ""
            ),
            "departments": DEPARTMENT_CHOICES,
            "locations": CAMPUS_LOCATION_CHOICES,
        },
    )


@publisher_required
@require_POST
def delete_event(request, event_id):
    event = get_object_or_404(Event, id=event_id)

    if (
        request.publisher_role == "staff"
        and event.created_by_id != request.user.id
    ):
        messages.error(
            request,
            "You can delete only events you created."
        )
        return redirect("manage_events")

    event.delete()
    messages.success(request, "Event deleted successfully.")

    return redirect("manage_events")


# --------------------------------------------------
# STAFF EVENT REGISTRATIONS
# --------------------------------------------------

@publisher_required
def staff_event_registrations(request, event_id=None):

    # ADMIN: Can view all events.
    if request.publisher_role == "admin":
        events = Event.objects.all()

    else:
        # STAFF: Own events, All Departments events,
        # and events belonging to their department.
        department = request.publisher_profile.department

        events = Event.objects.filter(
            Q(created_by=request.user) |
            Q(audience="ALL") |
            Q(
                audience="DEPARTMENT",
                department=department,
            )
        ).distinct()

    # SECOND PAGE: Registered students for selected event.
    if event_id is not None:

        event = get_object_or_404(events, id=event_id)

        registrations = (
            EventRegistration.objects
            .filter(event=event)
            .select_related("student", "event")
            .order_by("-registered_at")
        )

        return render(
            request,
            "events/staff_event_registrations/registered_students.html",
            {
                "event": event,
                "registrations": registrations,
                "publisher_role": request.publisher_role,
            },
        )

    # FIRST PAGE
    events = (
        events
        .annotate(registration_total=Count("registrations"))
        .order_by("-event_date")
    )

    total_registrations = EventRegistration.objects.filter(
        event__in=events
    ).count()

    return render(
        request,
        "events/staff_event_registrations/event_list.html",
        {
            "events": events,
            "publisher_role": request.publisher_role,
            "total_registrations": total_registrations,
        },
    )
