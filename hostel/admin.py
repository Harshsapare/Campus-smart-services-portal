from django.contrib import admin
from .models import HostelRequest

@admin.register(HostelRequest)
class HostelRequestAdmin(admin.ModelAdmin):
    list_display=("student","request_type","room_number","status","created_at","updated_at")
    search_fields=("student__username","room_number","description")
    list_filter=("request_type","status")
    list_editable=("status",)