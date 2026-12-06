
from django.urls import path

from . import views

urlpatterns = [
    path("", views.hostel_request_list, name="hostel_request_list"),
    path("create/", views.create_hostel_request, name="create_hostel_request"),
    path(
        "<int:request_id>/",
        views.hostel_request_detail,
        name="hostel_request_detail",
    ),
]
