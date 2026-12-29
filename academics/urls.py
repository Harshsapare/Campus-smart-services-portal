
from django.urls import path
from . import views

app_name = "academics"

urlpatterns = [
    path("courses/", views.course_details, name="course_details"),
    path(
        "courses/semester/<str:semester>/",
        views.course_semester_details,
        name="course_semester_details",
    ),

    path("staff-marks/", views.staff_marks, name="staff_marks"),
    path("staff-subjects/", views.staff_subjects, name="staff_subjects"),
    path("staff-timetable/", views.staff_timetable, name="staff_timetable"),
    path("my-marks/", views.student_marks, name="student_marks"),
    path("timetable/", views.student_timetable, name="student_timetable"),
]
