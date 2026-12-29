
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import student_required
from accounts.models import StudentProfile, StaffProfile

from .forms import ComplaintForm
from .models import Complaint


@student_required
def complaint_list(request):
    complaints = (
        Complaint.objects
        .filter(student=request.user)
        .order_by("-created_at")
    )

    return render(
        request,
        "complaints/student_complaints/complaint_list.html",
        {"complaints": complaints},
    )


@student_required
def create_complaint(request):
    if request.method == "POST":
        form = ComplaintForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            complaint = form.save(commit=False)
            complaint.student = request.user

            if complaint.destination == "DEPARTMENT":
                student_profile = StudentProfile.objects.filter(
                    user=request.user
                ).first()

                if not student_profile:
                    messages.error(
                        request,
                        "Your student profile was not found. "
                        "Please contact Admin.",
                    )
                    return redirect("create_complaint")

                complaint.department = student_profile.department

            else:
                complaint.department = ""

            complaint.save()

            messages.success(
                request,
                "Your complaint was submitted successfully.",
            )

            return redirect("complaint_list")

        messages.error(
            request,
            "Please correct the errors below.",
        )

    else:
        form = ComplaintForm(user=request.user)

    return render(
        request,
        "complaints/student_complaints/create_complaint.html",
        {"form": form},
    )


@student_required
def complaint_detail(request, complaint_id):
    complaint = get_object_or_404(
        Complaint,
        id=complaint_id,
        student=request.user,
    )

    return render(
        request,
        "complaints/student_complaints/complaint_detail.html",
        {"complaint": complaint},
    )


@login_required
def staff_complaints(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    if is_admin:
        complaints = Complaint.objects.filter(
            destination="DEPARTMENT"
        )

    elif staff_profile:
        complaints = Complaint.objects.filter(
            destination="DEPARTMENT",
            department=staff_profile.department,
        )

    else:
        messages.error(
            request,
            "You are not authorized to access complaints.",
        )
        return redirect("home")

    complaints = complaints.select_related(
        "student",
        "responded_by",
    ).order_by("-created_at")

    return render(
        request,
        "complaints/staff_complaints/staff_complaints.html",
        {
            "complaints": complaints,
            "is_admin": is_admin,
        },
    )


@login_required
def staff_complaint_detail(request, complaint_id):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    is_admin = (
        request.user.is_superuser
        or (request.user.is_staff and not staff_profile)
    )

    if is_admin:
        complaint = get_object_or_404(
            Complaint,
            id=complaint_id,
            destination="DEPARTMENT",
        )

    elif staff_profile:
        complaint = get_object_or_404(
            Complaint,
            id=complaint_id,
            destination="DEPARTMENT",
            department=staff_profile.department,
        )

    else:
        messages.error(
            request,
            "You are not authorized to access this complaint.",
        )
        return redirect("home")

    if request.method == "POST":
        new_status = request.POST.get("status", "")
        new_response = request.POST.get("response", "").strip()

        valid_statuses = dict(Complaint.STATUS_CHOICES)

        if new_status not in valid_statuses:
            messages.error(
                request,
                "Please select a valid complaint status.",
            )

        elif not new_response:
            messages.error(
                request,
                "Please enter a response for the student.",
            )

        else:
            complaint.status = new_status
            complaint.response = new_response
            complaint.responded_by = request.user
            complaint.save()

            messages.success(
                request,
                "Complaint updated successfully.",
            )

            return redirect(
                "staff_complaint_detail",
                complaint_id=complaint.id,
            )

    return render(
        request,
        "complaints/staff_complaints/staff_complaint_detail.html",
        {
            "complaint": complaint,
            "is_admin": is_admin,
        },
    )


@login_required
def admin_complaints(request):
    staff_profile = StaffProfile.objects.filter(
        user=request.user
    ).first()

    if not request.user.is_superuser and (
        staff_profile or not request.user.is_staff
    ):
        messages.error(
            request,
            "Only Admin can access Management complaints.",
        )
        return redirect("home")

    complaints = Complaint.objects.filter(
        destination="MANAGEMENT"
    ).select_related(
        "student",
        "responded_by",
    ).order_by("-created_at")

    return render(
        request,
        "complaints/admin_complaints/admin_complaints.html",
        {
            "complaints": complaints,
        },
    )
