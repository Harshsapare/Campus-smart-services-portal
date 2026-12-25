
from django import forms

from .models import (
    HostelRequest,
    ROOM_CHOICES,
)


class HostelRequestForm(forms.ModelForm):

    class Meta:
        model = HostelRequest

        fields = [
            "hostel_number",
            "floor",
            "room_number",
            "request_type",
            "description",
        ]

        widgets = {
            "hostel_number": forms.Select(
                attrs={"class": "form-control"}
            ),
            "floor": forms.Select(
                attrs={"class": "form-control"}
            ),
            "room_number": forms.Select(
                attrs={"class": "form-control"}
            ),
            "request_type": forms.Select(
                attrs={"class": "form-control"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "placeholder": "Describe your hostel request",
                    "rows": 5,
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["room_number"].choices = [
            ("", "Select a room")
        ]

        selected_floor = self.data.get("floor")

        if not selected_floor and self.instance and self.instance.pk:
            selected_floor = self.instance.floor

        if selected_floor:
            start = int(selected_floor) * 100 + 1
            end = start + 25

            self.fields["room_number"].choices += [
                (str(room), str(room))
                for room in range(start, end)
            ]

    def clean_room_number(self):
        room_number = self.cleaned_data["room_number"].strip()

        if not room_number:
            raise forms.ValidationError("Please select a room number.")

        return room_number

    def clean_description(self):
        description = self.cleaned_data["description"].strip()

        if len(description) < 10:
            raise forms.ValidationError(
                "Please provide at least 10 characters describing your request."
            )

        return description
