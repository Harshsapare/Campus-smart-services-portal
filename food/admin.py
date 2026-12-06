
from django.contrib import admin

from .models import FoodItem, FoodOrder, FoodOrderItem

for model in (FoodItem, FoodOrder, FoodOrderItem):
    try:
        admin.site.unregister(model)
    except admin.sites.NotRegistered:
        pass
