from django import forms
from .models import HostelRequest

class HostelRequestForm(forms.ModelForm):
    class Meta:
        model = HostelRequest
        fields = ["request_type", "room_number", "description"]
        widgets = {
            "room_number": forms.TextInput(attrs={"placeholder": "Example: A-204"}),
            "description": forms.Textarea(attrs={"placeholder": "Describe your hostel request","rows":5}),
        }