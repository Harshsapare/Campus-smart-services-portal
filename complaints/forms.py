from django import forms
from .models import Complaint


class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = [
            "title",
            "category",
            "description",
            "location",
        ]

        widgets = {
            "title": forms.TextInput(
                attrs={
                    "placeholder": "Enter complaint title"
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "placeholder": "Describe the problem",
                    "rows": 5
                }
            ),
            "location": forms.TextInput(
                attrs={
                    "placeholder": "Example: Block A - Room 204"
                }
            ),
        }