
from django.urls import path
from . import views
from . import fee_updates


urlpatterns = [
    path("", views.home_view, name="home"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_view, name="profile"),

    path("my-fees/", views.my_fees, name="my_fees"),
    path(
        "my-fees/demo-payment/",
        views.demo_fee_payment,
        name="demo_fee_payment",
    ),

    path(
        "my-fees/live-status/",
        fee_updates.student_fee_status,
        name="student_fee_status",
    ),
    path(
        "campus-admin/live-fee-status/",
        fee_updates.admin_fee_status,
        name="admin_fee_status",
    ),

    path(
        "forgot-password/",
        views.forgot_password_view,
        name="forgot_password",
    ),
]
