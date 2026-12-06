
from django import forms

from .models import HostelRequest


class HostelRequestForm(forms.ModelForm):
    class Meta:
        model = HostelRequest
        fields = [
            "request_type",
            "room_number",
            "description",
        ]

        widgets = {
            "request_type": forms.Select(
                attrs={"class": "form-control"}
            ),
            "room_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Example: A-204",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "placeholder": "Describe your hostel request",
                    "rows": 5,
                }
            ),
        }

    def clean_room_number(self):
        room_number = self.cleaned_data["room_number"].strip()

        if not room_number:
            raise forms.ValidationError("Room number is required.")

        return room_number

    def clean_description(self):
        description = self.cleaned_data["description"].strip()

        if len(description) < 10:
            raise forms.ValidationError(
                "Please provide at least 10 characters describing your request."
            )

        return description
