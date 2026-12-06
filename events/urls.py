
from django.urls import path

from . import views

urlpatterns = [
    path("", views.event_list, name="event_list"),
    path("my-events/", views.my_events, name="my_events"),
    path("<int:event_id>/", views.event_detail, name="event_detail"),
    path(
        "<int:event_id>/register/",
        views.register_event,
        name="register_event",
    ),
]
