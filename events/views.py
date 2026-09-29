from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404,redirect,render
from django.utils import timezone
from .models import Event,EventRegistration

@login_required
def event_list(request):
    events=Event.objects.filter(event_date__gte=timezone.now()).order_by("event_date")
    event_data=[]
    for event in events:
        registered_count=event.registrations.count()
        seats_remaining=max(event.capacity-registered_count,0)
        event_data.append({
            "event":event,
            "registered_count":registered_count,
            "seats_remaining":seats_remaining,
            "is_full":registered_count>=event.capacity
        })
    return render(request,"events/event_list.html",{"event_data":event_data})

@login_required
def event_detail(request,event_id):
    event=get_object_or_404(Event,id=event_id)
    registered=EventRegistration.objects.filter(event=event,student=request.user).exists()
    registration_count=event.registrations.count()
    seats_remaining=max(event.capacity-registration_count,0)
    is_full=registration_count>=event.capacity
    return render(request,"events/event_detail.html",{
        "event":event,
        "registered":registered,
        "registration_count":registration_count,
        "seats_remaining":seats_remaining,
        "is_full":is_full
    })

@login_required
def register_event(request,event_id):
    event=get_object_or_404(Event,id=event_id)
    if request.method=="POST":
        already_registered=EventRegistration.objects.filter(
            event=event,
            student=request.user
        ).exists()
        registration_count=event.registrations.count()
        if not already_registered and registration_count<event.capacity:
            EventRegistration.objects.create(
                event=event,
                student=request.user
            )
        return redirect("event_detail",event_id=event.id)
    return redirect("event_detail",event_id=event.id)

@login_required
def my_events(request):
    registrations=EventRegistration.objects.filter(
        student=request.user
    ).select_related("event").order_by("event__event_date")
    return render(request,"events/my_events.html",{"registrations":registrations})