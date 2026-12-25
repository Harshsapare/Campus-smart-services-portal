
from django.urls import path
from . import views

app_name = "attendance"

urlpatterns = [
    # Staff Attendance
    path(
        "mark/",
        views.staff_mark_attendance,
        name="staff_mark",
    ),

    # Student Attendance
    path(
        "my-attendance/",
        views.my_attendance,
        name="my_attendance",
    ),
    path(
        "my-attendance/history/",
        views.attendance_history,
        name="attendance_history",
    ),
    path(
        "my-attendance/semesters/",
        views.semester_attendance,
        name="semester_attendance",
    ),

    # Admin - Attendance Records
    path(
        "admin-attendance/records/",
        views.admin_attendance_records,
        name="admin_attendance_records",
    ),
    path(
        "admin-attendance/records/<str:department>/",
        views.admin_attendance_years,
        name="admin_attendance_years",
    ),
    path(
        "admin-attendance/records/<str:department>/year/<int:year>/",
        views.admin_attendance_students,
        name="admin_attendance_students",
    ),
    path(
        "admin-attendance/records/<str:department>/year/<int:year>/student/<int:student_id>/",
        views.admin_attendance_semesters,
        name="admin_attendance_semesters",
    ),
    path(
        "admin-attendance/records/<str:department>/year/<int:year>/student/<int:student_id>/semester/<int:semester>/",
        views.admin_attendance_semester_detail,
        name="admin_attendance_semester_detail",
    ),
    path(
        "admin-attendance/records/<str:department>/year/<int:year>/student/<int:student_id>/semester/<int:semester>/history/",
        views.admin_attendance_history,
        name="admin_attendance_history",
    ),

    # Admin - Manage Attendance
    path(
        "admin-attendance/manage/<str:department>/",
        views.manage_attendance_years,
        name="manage_attendance_years",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/",
        views.manage_attendance_options,
        name="manage_attendance_options",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/subjects/",
        views.manage_attendance_subjects,
        name="manage_attendance_subjects",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/subject/<int:timetable_id>/students/",
        views.manage_attendance_students,
        name="manage_attendance_students",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/all-students/",
        views.manage_attendance_all_students,
        name="manage_attendance_all_students",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/student/<int:student_id>/semesters/",
        views.manage_attendance_semesters,
        name="manage_attendance_semesters",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/student/<int:student_id>/semester/<int:semester>/",
        views.manage_attendance_semester_detail,
        name="manage_attendance_semester_detail",
    ),
    path(
        "admin-attendance/manage/<str:department>/year/<int:year>/student/<int:student_id>/semester/<int:semester>/history/",
        views.manage_attendance_history,
        name="manage_attendance_history",
    ),

    # Admin Dashboard
    path(
        "",
        views.admin_attendance_dashboard,
        name="admin_attendance_dashboard",
    ),
]
