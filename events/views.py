
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import student_required
from .models import Event, EventRegistration


@student_required
def event_list(request):
    events = (
        Event.objects
        .filter(event_date__gte=timezone.now())
        .order_by("event_date")
    )

    event_data = []

    for event in events:
        registered_count = event.registrations.count()

        event_data.append({
            "event": event,
            "registered_count": registered_count,
            "seats_remaining": event.available_seats,
            "is_full": event.is_full,
        })

    return render(
        request,
        "events/event_list.html",
        {"event_data": event_data},
    )


@student_required
def event_detail(request, event_id):
    event = get_object_or_404(Event, id=event_id)

    registered = EventRegistration.objects.filter(
        event=event,
        student=request.user,
    ).exists()

    return render(
        request,
        "events/event_detail.html",
        {
            "event": event,
            "registered": registered,
            "registration_count": event.registered_count,
            "seats_remaining": event.available_seats,
            "is_full": event.is_full,
        },
    )


@student_required
@require_POST
def register_event(request, event_id):
    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().get(id=event_id)

            if event.event_date < timezone.now():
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

    return redirect("event_detail", event_id=event_id)


@student_required
def my_events(request):
    registrations = (
        EventRegistration.objects
        .filter(student=request.user)
        .select_related("event")
        .order_by("event__event_date")
    )

    return render(
        request,
        "events/my_events.html",
        {"registrations": registrations},
    )
