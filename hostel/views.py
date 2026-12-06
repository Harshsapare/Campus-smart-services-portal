
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import student_required
from .forms import HostelRequestForm
from .models import HostelRequest


@student_required
def hostel_request_list(request):
    hostel_requests = (
        HostelRequest.objects
        .filter(student=request.user)
        .order_by("-created_at")
    )

    return render(
        request,
        "hostel/hostel_request_list.html",
        {"requests": hostel_requests},
    )


@student_required
def create_hostel_request(request):
    if request.method == "POST":
        form = HostelRequestForm(request.POST)

        if form.is_valid():
            hostel_request = form.save(commit=False)
            hostel_request.student = request.user
            hostel_request.save()

            messages.success(
                request,
                "Your hostel request was submitted successfully.",
            )

            return redirect("hostel_request_list")

        messages.error(
            request,
            "Please correct the errors below.",
        )

    else:
        form = HostelRequestForm()

    return render(
        request,
        "hostel/create_hostel_request.html",
        {"form": form},
    )


@student_required
def hostel_request_detail(request, request_id):
    hostel_request = get_object_or_404(
        HostelRequest,
        id=request_id,
        student=request.user,
    )

    return render(
        request,
        "hostel/hostel_request_detail.html",
        {"hostel_request": hostel_request},
    )
