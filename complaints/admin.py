from django.contrib import admin
from .models import Complaint

@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display=("title","student","category","location","status","created_at")
    search_fields=("title","student__username","location")
    list_filter=("category","status")
    list_editable=("status",)