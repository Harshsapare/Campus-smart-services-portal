from django.contrib.auth import authenticate,login,logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render,redirect
from .forms import RegistrationForm,ProfileUpdateForm
from .models import StudentProfile
from complaints.models import Complaint
from food.models import FoodOrder
from events.models import EventRegistration
from hostel.models import HostelRequest
from notices.models import Notice

def home_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request,"home.html")

def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method=="POST":
        form=RegistrationForm(request.POST)
        if form.is_valid():
            user=User.objects.create_user(
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"]
            )
            StudentProfile.objects.create(
                user=user,
                student_id=form.cleaned_data["student_id"],
                department=form.cleaned_data["department"],
                year=form.cleaned_data["year"],
                phone=form.cleaned_data["phone"]
            )
            login(request,user)
            return redirect("dashboard")
    else:
        form=RegistrationForm()
    return render(request,"accounts/register.html",{"form":form})

def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method=="POST":
        username=request.POST.get("username")
        password=request.POST.get("password")
        user=authenticate(request,username=username,password=password)
        if user is not None:
            login(request,user)
            return redirect("dashboard")
        return render(request,"accounts/login.html",{"error":"Invalid username or password."})
    return render(request,"accounts/login.html")

@login_required
def dashboard(request):
    complaints_count=Complaint.objects.filter(student=request.user).count()
    food_orders_count=FoodOrder.objects.filter(student=request.user).count()
    events_count=EventRegistration.objects.filter(student=request.user).count()
    hostel_requests_count=HostelRequest.objects.filter(student=request.user).count()

    recent_complaints=Complaint.objects.filter(
        student=request.user
    ).order_by("-created_at")[:3]

    recent_orders=FoodOrder.objects.filter(
        student=request.user
    ).order_by("-ordered_at")[:3]

    upcoming_events=EventRegistration.objects.filter(
        student=request.user
    ).select_related("event").order_by("event__event_date")[:3]

    recent_hostel_requests=HostelRequest.objects.filter(
        student=request.user
    ).order_by("-created_at")[:3]

    notices=Notice.objects.filter(
        is_active=True
    ).order_by("-created_at")[:5]

    context={
        "complaints_count":complaints_count,
        "food_orders_count":food_orders_count,
        "events_count":events_count,
        "hostel_requests_count":hostel_requests_count,
        "recent_complaints":recent_complaints,
        "recent_orders":recent_orders,
        "upcoming_events":upcoming_events,
        "recent_hostel_requests":recent_hostel_requests,
        "notices":notices,
    }
    return render(request,"accounts/dashboard.html",context)

@login_required
def profile_view(request):
    profile,created=StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={
            "student_id":f"TEMP{request.user.id}",
            "department":"Not Specified",
            "year":1,
            "phone":""
        }
    )
    if request.method=="POST":
        form=ProfileUpdateForm(request.POST,request.FILES,instance=profile)
        if form.is_valid():
            form.save()
            return redirect("profile")
    else:
        form=ProfileUpdateForm(instance=profile)
    return render(request,"accounts/profile.html",{"profile":profile,"form":form})

def logout_view(request):
    logout(request)
    return redirect("home")