from django.contrib import admin
from .models import FoodItem,FoodOrder,FoodOrderItem

@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display=("name","price","available")
    search_fields=("name",)
    list_filter=("available",)

@admin.register(FoodOrder)
class FoodOrderAdmin(admin.ModelAdmin):
    list_display=("id","student","status","total_amount","ordered_at")
    search_fields=("student__username",)
    list_filter=("status","ordered_at")
    list_editable=("status",)
    readonly_fields=("ordered_at","total_amount")

    @admin.display(description="Total Amount")
    def total_amount(self,obj):
        return f"₹{obj.total_price:.2f}"

@admin.register(FoodOrderItem)
class FoodOrderItemAdmin(admin.ModelAdmin):
    list_display=("order","food_item","quantity")
    search_fields=("order__student__username","food_item__name")