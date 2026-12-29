
from django.urls import path
from . import views
from . import fee_updates
from . import admin_dashboard

urlpatterns = [
    path("", views.home_view, name="home"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_view, name="profile"),

    # STUDENT FEES
    path("my-fees/", views.my_fees, name="my_fees"),
    path(
        "my-fees/payment-history/",
        views.payment_history,
        name="payment_history",
    ),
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

    # ADMIN FEE STATUS
    path(
        "campus-admin/live-fee-status/",
        fee_updates.admin_fee_status,
        name="admin_fee_status",
    ),

    # AUTHENTICATION
    path(
        "forgot-password/",
        views.forgot_password_view,
        name="forgot_password",
    ),
    path(
        "staff-login/",
        views.staff_login_view,
        name="staff_login",
    ),

    # STAFF
    path(
        "staff-dashboard/",
        views.staff_dashboard_view,
        name="staff_dashboard",
    ),
    path(
        "staff-student-profiles/",
        views.staff_student_profiles,
        name="staff_student_profiles",
    ),

    # CAMPUS ADMIN
    path(
        "campus-admin/",
        admin_dashboard.admin_dashboard,
        name="admin_dashboard",
    ),
    path(
        "project-info/",
        views.project_info_view,
        name="project_info",
    ),
]
