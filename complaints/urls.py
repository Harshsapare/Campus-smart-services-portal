
from django.urls import path
from . import views

urlpatterns = [
    path("", views.complaint_list, name="complaint_list"),
    path("create/", views.create_complaint, name="create_complaint"),

    # Staff and Admin complaint management
    path(
        "staff/",
        views.staff_complaints,
        name="staff_complaints",
    ),
    path(
        "staff/<int:complaint_id>/",
        views.staff_complaint_detail,
        name="staff_complaint_detail",
    ),

    # Student complaint details
    path(
        "<int:complaint_id>/",
        views.complaint_detail,
        name="complaint_detail",
    ),
    path(
        "admin-management/",
        views.admin_complaints,
        name="admin_complaints",
    ),
]
