
from django.urls import path
from . import views

urlpatterns = [
    # Student event pages
    path("", views.event_list, name="event_list"),
    path("my-events/", views.my_events, name="my_events"),
    path("<int:event_id>/", views.event_detail, name="event_detail"),
    path(
        "<int:event_id>/register/",
        views.register_event,
        name="register_event",
    ),

    # Staff and Admin event management
    path("manage/", views.manage_events, name="manage_events"),
    path("create/", views.create_event, name="create_event"),
    path(
        "<int:event_id>/edit/",
        views.edit_event,
        name="edit_event",
    ),
    path(
        "<int:event_id>/delete/",
        views.delete_event,
        name="delete_event",
    ),

    # Staff Event Registrations - First Page
    path(
        "staff-registrations/",
        views.staff_event_registrations,
        name="staff_event_registrations",
    ),

    # Staff Event Registrations - Second Page
    path(
        "staff-registrations/<int:event_id>/",
        views.staff_event_registrations,
        name="staff_event_registered_students",
    ),
]
