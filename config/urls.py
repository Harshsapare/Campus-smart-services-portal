
from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import logout as auth_logout
from django.shortcuts import redirect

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
    # Admin logout - keep this BEFORE admin/
    path("admin/logout/", admin_logout_view, name="admin_logout"),

    path("admin/", admin.site.urls),

    # Main homepage, login and student pages
    path("", include("accounts.urls")),

    # Custom Campus Admin Dashboard
    path("campus-admin/", include("accounts.admin_dashboard_urls")),

    # Campus services
    path("complaints/", include("complaints.urls")),
    path("food/", include("food.urls")),
    path("events/", include("events.urls")),
    path("hostel/", include("hostel.urls")),
    path("notices/", include("notices.urls")),
    path("hotel-manager/", include("food.manager_urls")),
    path("academics/", include("academics.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
