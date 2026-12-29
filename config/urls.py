
from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import logout as auth_logout
from django.shortcuts import redirect
from accounts.admin_forms import SuperuserAdminAuthenticationForm
from attendance import views as attendance_views

admin.site.login_form = SuperuserAdminAuthenticationForm

# Hide the "View site" link in Django Admin
admin.site.site_url = None

admin.site.site_header = "Campus Smart Services Portal - Administration"
admin.site.site_title = "Campus Admin"
admin.site.index_title = "Welcome to Campus Administration"


# Redirect Django Admin logout to the public homepage
def admin_logout_view(request):
    auth_logout(request)
    return redirect("/")


urlpatterns = [
    # Android Native App APIs
    path("api/", include("api.urls")),
    
    # Admin logout
    path("admin/logout/", admin_logout_view, name="admin_logout"),

    # Attendance pages inside Django Admin
    path(
        "admin/attendance/manage/",
        attendance_views.manage_attendance_departments,
        name="admin_manage_attendance",
    ),
    path(
        "admin/attendance/records/",
        attendance_views.admin_attendance_records,
        name="admin_attendance_records",
    ),

    # Main Django Administration
    path("admin/", admin.site.urls),

    # Main homepage, login and student pages
    path("", include("accounts.urls")),

    # Campus services
    path("complaints/", include("complaints.urls")),
    path("food/", include("food.urls")),
    path("events/", include("events.urls")),
    path("hostel/", include("hostel.urls")),
    path("notices/", include("notices.urls")),
    path("hotel-manager/", include("food.manager_urls")),
    path("academics/", include("academics.urls")),

    # Notifications
    path("notifications/", include("notifications.urls")),

    # Existing Attendance URLs
    path("attendance/", include("attendance.urls")),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
