
from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    path("history/", views.notification_history, name="history"),
    path("acknowledge/", views.acknowledge_all, name="acknowledge_all"),
    path(
        "acknowledge-timetable/",
        views.acknowledge_timetable,
        name="acknowledge_timetable",
    ),
]
