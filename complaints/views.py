
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import student_required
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
        "complaints/complaint_list.html",
        {"complaints": complaints},
    )


@student_required
def create_complaint(request):
    if request.method == "POST":
        form = ComplaintForm(request.POST)

        if form.is_valid():
            complaint = form.save(commit=False)
            complaint.student = request.user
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
        form = ComplaintForm()

    return render(
        request,
        "complaints/create_complaint.html",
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
        "complaints/complaint_detail.html",
        {"complaint": complaint},
    )
