
import json

from django import forms

from accounts.models import StudentProfile
from academics.models import StudentAcademicRecord
from .models import Complaint


CATEGORY_ISSUES = {
    "ACADEMIC": [
        ("Faculty / Teaching", "Faculty / Teaching"),
        ("Subjects / Syllabus", "Subjects / Syllabus"),
        ("Internal Marks", "Internal Marks"),
        ("Semester Examination", "Semester Examination"),
        ("Attendance", "Attendance"),
        ("Timetable", "Timetable"),
        ("Assignments / Projects", "Assignments / Projects"),
        ("Laboratory / Practical Classes", "Laboratory / Practical Classes"),
    ],
    "ADMINISTRATION": [
        ("Student Registration", "Student Registration"),
        ("ID Card", "ID Card"),
        ("Certificates / Documents", "Certificates / Documents"),
        ("Bonafide / Transfer Certificate", "Bonafide / Transfer Certificate"),
        ("Scholarship", "Scholarship"),
        ("Fee Payment / Fee Receipt", "Fee Payment / Fee Receipt"),
        ("College Office", "College Office"),
    ],
    "CAMPUS": [
        ("Classrooms", "Classrooms"),
        ("Computer Labs", "Computer Labs"),
        ("Library", "Library"),
        ("Wi-Fi / Internet", "Wi-Fi / Internet"),
        ("Drinking Water", "Drinking Water"),
        ("Washrooms", "Washrooms"),
        ("Electricity / Fans / AC", "Electricity / Fans / AC"),
        ("Furniture", "Furniture"),
        ("Campus Cleanliness", "Campus Cleanliness"),
    ],
    "TRANSPORT": [
        ("Bus Timing", "Bus Timing"),
        ("Bus Route", "Bus Route"),
        ("Driver / Staff", "Driver / Staff"),
        ("Bus Condition", "Bus Condition"),
        ("Transport Fees", "Transport Fees"),
    ],
    "OTHER": [
        ("Sports Facilities", "Sports Facilities"),
        ("Cultural Activities", "Cultural Activities"),
        ("Placement / Training", "Placement / Training"),
        ("Medical Facilities", "Medical Facilities"),
        ("Security", "Security"),
        ("Ragging / Harassment", "Ragging / Harassment"),
        ("Other", "Other"),
    ],
}


SHARED_LOCATIONS = [
    ("Administrative Building", "Administrative Building"),
    ("Examination Branch", "Examination Branch"),
    ("Library", "Library"),
    ("Auditorium", "Auditorium"),
    ("Seminar Hall", "Seminar Hall"),
    ("Canteen", "Canteen"),
    ("Medical Room", "Medical Room"),
    ("Sports Ground", "Sports Ground"),
    ("Open-Air Theatre", "Open-Air Theatre"),
    ("Parking Area", "Parking Area"),
    ("Main Entrance", "Main Entrance"),
    ("Transport Office", "Transport Office"),
]


DEPARTMENT_BLOCKS = {
    "CSE": "A",
    "ECE": "B",
    "EEE": "C",
    "CVL": "D",
    "MEC": "E",
    "CHE": "F",
}


def get_department_locations(department):
    block = DEPARTMENT_BLOCKS.get(department)

    if not block:
        return []

    locations = []

    floors = [
        ("Ground Floor", range(1, 6)),
        ("First Floor", range(6, 11)),
        ("Second Floor", range(11, 16)),
        ("Third Floor", range(16, 21)),
    ]

    for floor_name, room_numbers in floors:
        for room_number in room_numbers:
            room = f"{block}-{room_number:02d}"

            locations.append((
                room,
                f"{room} - {floor_name}",
            ))

    return locations


def get_academic_year_locations(profile):
    if not profile:
        return []

    academic_record = StudentAcademicRecord.objects.filter(
        student=profile
    ).first()

    if not academic_record:
        return []

    current_year = academic_record.current_year

    year_room_ranges = {
        1: range(1, 6),
        2: range(6, 11),
        3: range(11, 16),
        4: range(16, 21),
    }

    block = DEPARTMENT_BLOCKS.get(profile.department)
    room_numbers = year_room_ranges.get(current_year)

    if not block or not room_numbers:
        return []

    floor_names = {
        1: "Ground Floor",
        2: "First Floor",
        3: "Second Floor",
        4: "Third Floor",
    }

    locations = []

    for room_number in room_numbers:
        room = f"{block}-{room_number:02d}"

        locations.append((
            room,
            f"{room} - {floor_names[current_year]}",
        ))

    return locations


class ComplaintForm(forms.ModelForm):

    issue = forms.ChoiceField(
        choices=[("", "Select a specific issue")],
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    destination = forms.ChoiceField(
        choices=[
            ("DEPARTMENT", "Department"),
            ("MANAGEMENT", "Management"),
        ],
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    location = forms.ChoiceField(
        choices=[("", "Select complaint location")],
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        self.profile = None

        if self.user:
            self.profile = StudentProfile.objects.filter(
                user=self.user
            ).first()

        category = (
            self.data.get("category")
            if self.is_bound
            else self.initial.get("category")
        )

        self.fields["issue"].choices = [
            ("", "Select a specific issue")
        ] + CATEGORY_ISSUES.get(category, [])

        if category == "ACADEMIC":
            self.fields["destination"].choices = [
                ("DEPARTMENT", "Department"),
                ("MANAGEMENT", "Management"),
            ]

            locations = get_academic_year_locations(self.profile)

        else:
            self.fields["destination"].choices = [
                ("MANAGEMENT", "Management"),
            ]

            locations = []

            if self.profile:
                locations = get_department_locations(
                    self.profile.department
                )

            locations += SHARED_LOCATIONS

        self.fields["location"].choices = [
            ("", "Select complaint location")
        ] + locations

        # Pass the academic-year rooms to the template JavaScript.
        self.fields["location"].widget.attrs[
            "data-academic-locations"
        ] = json.dumps(
            get_academic_year_locations(self.profile)
        )

        # Also preserve all normal locations for JavaScript.
        self.fields["location"].widget.attrs[
            "data-normal-locations"
        ] = json.dumps(locations if category != "ACADEMIC" else (
            get_department_locations(self.profile.department)
            + SHARED_LOCATIONS if self.profile else SHARED_LOCATIONS
        ))

    class Meta:
        model = Complaint

        fields = [
            "title",
            "category",
            "issue",
            "description",
            "location",
            "destination",
        ]

        widgets = {
            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter complaint title",
            }),
            "category": forms.Select(attrs={
                "class": "form-control",
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Describe the problem",
                "rows": 5,
            }),
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()

        if len(title) < 5:
            raise forms.ValidationError(
                "Complaint title must contain at least 5 characters."
            )

        return title

    def clean_description(self):
        description = self.cleaned_data["description"].strip()

        if len(description) < 10:
            raise forms.ValidationError(
                "Description must contain at least 10 characters."
            )

        return description

    def clean(self):
        cleaned_data = super().clean()

        category = cleaned_data.get("category")
        issue = cleaned_data.get("issue")
        destination = cleaned_data.get("destination")
        location = cleaned_data.get("location")

        if category and issue:
            valid_issues = dict(
                CATEGORY_ISSUES.get(category, [])
            )

            if issue not in valid_issues:
                self.add_error(
                    "issue",
                    "Please select a valid issue for this category.",
                )

        if category != "ACADEMIC" and destination != "MANAGEMENT":
            self.add_error(
                "destination",
                "Only Academic Issues can be sent to a department.",
            )

        if category == "ACADEMIC":
            valid_locations = dict(
                get_academic_year_locations(self.profile)
            )

            if not valid_locations:
                self.add_error(
                    "location",
                    "Your current academic year could not be found. "
                    "Please contact the college administration.",
                )

        else:
            valid_locations = dict(SHARED_LOCATIONS)

            if self.profile:
                valid_locations.update(
                    dict(
                        get_department_locations(
                            self.profile.department
                        )
                    )
                )

        if location and location not in valid_locations:
            self.add_error(
                "location",
                "Please select a valid location for this complaint.",
            )

        return cleaned_data
