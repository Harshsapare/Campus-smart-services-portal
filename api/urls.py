from django.urls import path
from . import views

urlpatterns = [
    path("", views.api_home, name="api_home"),
    path("login/", views.android_login, name="android_login"),
]