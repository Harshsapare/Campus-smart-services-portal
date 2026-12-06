
from django import forms

from .models import FoodItem


class FoodOrderForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        food_items = FoodItem.objects.filter(
            available=True
        ).order_by("name")

        for item in food_items:
            self.fields[f"food_{item.id}"] = forms.IntegerField(
                label=f"{item.name} (₹{item.price})",
                min_value=0,
                max_value=10,
                initial=0,
                required=False,
                widget=forms.NumberInput(
                    attrs={
                        "min": 0,
                        "max": 10,
                        "step": 1,
                    }
                ),
            )
