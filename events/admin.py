
from django.contrib import admin
from django.shortcuts import render, get_object_or_404
from django.urls import path, reverse
from django.http import Http404
from django.core.exceptions import PermissionDenied
from django.utils.http import url_has_allowed_host_and_scheme
from urllib.parse import urlencode
from django.contrib.auth import get_user_model
from accounts.models import StudentProfile, DEPARTMENT_CHOICES

from .models import Event, EventRegistration


class EventRegistrationAdmin(admin.ModelAdmin):

    change_list_template = (
        "admin/events/eventregistration/dashboard.html"
    )

    change_form_template = (
        "admin/events/eventregistration/change_form.html"
    )

    list_display = ("event", "student", "registered_at")
    search_fields = ("event__title", "student__username", "student__email")
    list_filter = ("event", "registered_at")
    readonly_fields = ("registered_at",)
    list_select_related = ("event", "student")

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def render_change_form(
        self, request, context, add=False, change=False,
        form_url="", obj=None
    ):
        context["back_url"] = reverse(
            "admin:events_eventregistration_changelist"
        )

        return super().render_change_form(
            request,
            context,
            add=add,
            change=change,
            form_url=form_url,
            obj=obj,
        )

    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                "overall-events/",
                self.admin_site.admin_view(self.overall_events_view),
                name="events_eventregistration_overall",
            ),
            path(
                "departments/",
                self.admin_site.admin_view(self.departments_view),
                name="events_eventregistration_departments",
            ),
            path(
                "department/<str:department>/",
                self.admin_site.admin_view(self.department_events_view),
                name="events_eventregistration_department",
            ),
            path(
                "published-all/",
                self.admin_site.admin_view(self.published_events_view),
                name="events_eventregistration_published",
            ),
            path(
                "event/<int:event_id>/participants/",
                self.admin_site.admin_view(self.event_participants_view),
                name="events_eventregistration_participants",
            ),
        ]

        return custom_urls + urls

    def get_dashboard_context(self, request):

        return {
            **self.admin_site.each_context(request),
            "title": "Event Registration Dashboard",

            "overall_count": Event.objects.count(),

            "department_count": Event.objects.filter(
                audience="DEPARTMENT"
            ).count(),

            "published_count": Event.objects.filter(
                audience="ALL"
            ).count(),

            "overall_url": reverse(
                "admin:events_eventregistration_overall"
            ),

            "departments_url": reverse(
                "admin:events_eventregistration_departments"
            ),

            "published_url": reverse(
                "admin:events_eventregistration_published"
            ),

            "add_url": reverse(
                "admin:events_eventregistration_add"
            ),
        }

    def changelist_view(self, request, extra_context=None):

        if not request.user.is_superuser:
            raise PermissionDenied

        context = self.get_dashboard_context(request)

        if extra_context:
            context.update(extra_context)

        return render(
            request,
            self.change_list_template,
            context,
        )

    def build_event_rows(self, events, back_url):

        rows = []

        for event in events:

            participants_url = reverse(
                "admin:events_eventregistration_participants",
                args=[event.pk],
            )

            participants_url += "?" + urlencode({
                "back": back_url
            })

            rows.append({
                "event": event,
                "student_count": event.registrations.count(),
                "participants_url": participants_url,
            })

        return rows

    def overall_events_view(self, request):

        if not request.user.is_superuser:
            raise PermissionDenied

        events = Event.objects.all().order_by("event_date")

        back_url = reverse(
            "admin:events_eventregistration_changelist"
        )

        context = {
            **self.admin_site.each_context(request),
            "title": "Overall Events",
            "heading": "Overall Events",
            "description": (
                "All events, including department-specific events "
                "and events published to all departments."
            ),
            "event_rows": self.build_event_rows(events, back_url),
            "back_url": back_url,
        }

        return render(
            request,
            "admin/events/eventregistration/event_list.html",
            context,
        )

    def departments_view(self, request):

        if not request.user.is_superuser:
            raise PermissionDenied

        department_rows = []

        for code, name in DEPARTMENT_CHOICES:

            count = Event.objects.filter(
                audience="DEPARTMENT",
                department=code,
            ).count()

            department_rows.append({
                "code": code,
                "name": name,
                "event_count": count,
                "url": reverse(
                    "admin:events_eventregistration_department",
                    args=[code],
                ),
            })

        context = {
            **self.admin_site.each_context(request),
            "title": "Department Events",
            "heading": "Departments",
            "description": "Select a department to view its events.",
            "department_rows": department_rows,
            "back_url": reverse(
                "admin:events_eventregistration_changelist"
            ),
        }

        return render(
            request,
            "admin/events/eventregistration/department_list.html",
            context,
        )

    def department_events_view(self, request, department):

        if not request.user.is_superuser:
            raise PermissionDenied

        department_name = dict(DEPARTMENT_CHOICES).get(department)

        if not department_name:
            raise Http404("Department not found.")

        events = Event.objects.filter(
            audience="DEPARTMENT",
            department=department,
        ).order_by("event_date")

        back_url = reverse(
            "admin:events_eventregistration_departments"
        )

        context = {
            **self.admin_site.each_context(request),
            "title": f"{department_name} Events",
            "heading": f"{department_name} Events",
            "description": "Events created for this department.",
            "event_rows": self.build_event_rows(events, back_url),
            "back_url": back_url,
        }

        return render(
            request,
            "admin/events/eventregistration/event_list.html",
            context,
        )

    def published_events_view(self, request):

        if not request.user.is_superuser:
            raise PermissionDenied

        events = Event.objects.filter(
            audience="ALL"
        ).order_by("event_date")

        back_url = reverse(
            "admin:events_eventregistration_changelist"
        )

        context = {
            **self.admin_site.each_context(request),
            "title": "Published to All Departments",
            "heading": "Published to All Departments",
            "description": (
                "Events available to students across all departments."
            ),
            "event_rows": self.build_event_rows(events, back_url),
            "back_url": back_url,
        }

        return render(
            request,
            "admin/events/eventregistration/event_list.html",
            context,
        )

    def event_participants_view(self, request, event_id):

        if not request.user.is_superuser:
            raise PermissionDenied

        event = get_object_or_404(Event, pk=event_id)

        registrations = list(
            EventRegistration.objects.filter(
                event=event
            ).select_related(
                "student"
            ).order_by("registered_at")
        )

        profiles = StudentProfile.objects.filter(
            user_id__in=[
                registration.student_id
                for registration in registrations
            ]
        )

        profiles_by_user = {
            profile.user_id: profile
            for profile in profiles
        }

        participant_rows = []

        for registration in registrations:

            user = registration.student
            profile = profiles_by_user.get(user.pk)

            participant_rows.append({
                "name": user.get_full_name() or user.username,
                "username": user.username,

                "student_id": (
                    profile.student_id
                    if profile else "Not available"
                ),

                "department": (
                    profile.department
                    if profile else "Not available"
                ),

                "registered_at": registration.registered_at,
            })

        requested_back_url = request.GET.get("back", "")

        event_registration_path = reverse(
            "admin:events_eventregistration_changelist"
        )

        allowed_back_url = (
            requested_back_url.startswith(event_registration_path)
            and url_has_allowed_host_and_scheme(
                requested_back_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )
        )

        if not allowed_back_url:
            requested_back_url = event_registration_path

        context = {
            **self.admin_site.each_context(request),
            "title": f"{event.title} Participants",
            "event": event,
            "participant_rows": participant_rows,
            "participant_count": len(participant_rows),
            "back_url": requested_back_url,
        }

        return render(
            request,
            "admin/events/eventregistration/participants.html",
            context,
        )


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):

    change_list_template = (
        "admin/events/event/change_list.html"
    )

    change_form_template = (
        "admin/events/event/change_form.html"
    )

    actions = None

    list_display = (
        "title",
        "location",
        "event_date",
        "department",
        "audience",
        "capacity",
        "registered_count",
        "available_seats",
    )

    search_fields = (
        "title",
        "description",
        "location",
        "department",
    )

    list_filter = ()

    readonly_fields = ("created_at",)

    list_select_related = ("created_by",)

    def render_change_form(
        self, request, context, add=False, change=False,
        form_url="", obj=None
    ):
        context["back_url"] = reverse(
            "admin:events_event_changelist"
        )

        return super().render_change_form(
            request,
            context,
            add=add,
            change=change,
            form_url=form_url,
            obj=obj,
        )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related(
            "registrations"
        )

    def changelist_view(self, request, extra_context=None):

        extra_context = extra_context or {}

        extra_context.update({
            "total_events": Event.objects.count(),

            "total_registrations": EventRegistration.objects.count(),

            "department_events": Event.objects.filter(
                audience="DEPARTMENT"
            ).count(),

            "all_department_events": Event.objects.filter(
                audience="ALL"
            ).count(),
        })

        return super().changelist_view(
            request,
            extra_context=extra_context,
        )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "created_by":
            User = get_user_model()
            kwargs["queryset"] = User.objects.filter(
                username="harsha",
                is_superuser=True
            )

        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )


admin.site.register(EventRegistration, EventRegistrationAdmin)
