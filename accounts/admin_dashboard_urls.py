
from django.urls import path

from . import admin_dashboard

urlpatterns = [
    path("", admin_dashboard.admin_dashboard, name="admin_dashboard"),
]
