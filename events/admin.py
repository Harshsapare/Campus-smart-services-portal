from django.contrib import admin
from .models import Event, EventRegistration

@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "location", "event_date", "capacity")
    search_fields = ("title", "location")
    list_filter = ("event_date",)

@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ("event", "student", "registered_at")
    search_fields = ("event__title", "student__username")