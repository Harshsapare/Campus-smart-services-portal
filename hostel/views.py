from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from .forms import HostelRequestForm
from .models import HostelRequest

@login_required
def hostel_request_list(request):
    requests = HostelRequest.objects.filter(student=request.user).order_by("-created_at")
    return render(request, "hostel/hostel_request_list.html", {"requests": requests})

@login_required
def create_hostel_request(request):
    if request.method == "POST":
        form = HostelRequestForm(request.POST)
        if form.is_valid():
            hostel_request = form.save(commit=False)
            hostel_request.student = request.user
            hostel_request.save()
            return redirect("hostel_request_list")
    else:
        form = HostelRequestForm()
    return render(request, "hostel/create_hostel_request.html", {"form": form})

@login_required
def hostel_request_detail(request, request_id):
    hostel_request = get_object_or_404(
        HostelRequest,
        id=request_id,
        student=request.user
    )
    return render(request, "hostel/hostel_request_detail.html", {"hostel_request": hostel_request})