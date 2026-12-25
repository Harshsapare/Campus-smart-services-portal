from django.urls import path
from . import views

urlpatterns = [
    # Student notice pages
    path("", views.notice_list, name="notice_list"),
    path(
        "category/<str:category>/",
        views.notice_category,
        name="notice_category",
    ),
    path("<int:notice_id>/", views.notice_detail, name="notice_detail"),

    # Staff and Admin notice management
    path("manage/", views.manage_notices, name="manage_notices"),
    path("create/", views.create_notice, name="create_notice"),
    path(
        "<int:notice_id>/edit/",
        views.edit_notice,
        name="edit_notice",
    ),
    path(
        "<int:notice_id>/delete/",
        views.delete_notice,
        name="delete_notice",
    ),
]