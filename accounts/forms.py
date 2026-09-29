from django import forms
from django.contrib.auth.models import User
from .models import StudentProfile

class RegistrationForm(forms.Form):
    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)
    student_id = forms.CharField(max_length=20)
    department = forms.CharField(max_length=100)
    year = forms.IntegerField(min_value=1, max_value=6)
    phone = forms.CharField(max_length=15)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Username already exists.")
        return username

    def clean_student_id(self):
        student_id = self.cleaned_data["student_id"]
        if StudentProfile.objects.filter(student_id=student_id).exists():
            raise forms.ValidationError("Student ID already exists.")
        return student_id

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")
        return cleaned_data

class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["department", "year", "phone", "profile_image"]
        widgets = {
            "department": forms.TextInput(attrs={"placeholder": "Enter department"}),
            "year": forms.NumberInput(attrs={"min": 1, "max": 6}),
            "phone": forms.TextInput(attrs={"placeholder": "Enter phone number"}),
        }