
from django.contrib.auth import authenticate, get_user_model
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.authtoken.models import Token
from rest_framework.response import Response

from accounts.models import (
    StudentProfile,
    StaffProfile,
    HotelManagerProfile,
)


@api_view(["GET"])
def api_home(request):
    return Response({
        "status": "success",
        "message": "Campus Smart Services API is working!"
    })


@api_view(["POST"])
@permission_classes([AllowAny])
def android_login(request):
    identifier = request.data.get("username", "").strip()
    password = request.data.get("password", "")

    if not identifier or not password:
        return Response({
            "status": "error",
            "message": "Username and password are required."
        }, status=400)

    User = get_user_model()

    # Find account using username or email.
    account = User.objects.filter(username__iexact=identifier).first()

    if account is None:
        account = User.objects.filter(email__iexact=identifier).first()

    # Also support Student ID.
    if account is None:
        student = StudentProfile.objects.filter(
            student_id__iexact=identifier
        ).select_related("user").first()

        if student:
            account = student.user

    if account is None:
        return Response({
            "status": "error",
            "message": "Invalid username or password."
        }, status=401)

    user = authenticate(
        request,
        username=account.username,
        password=password
    )

    if user is None:
        return Response({
            "status": "error",
            "message": "Invalid username or password."
        }, status=401)

    # Identify the user's actual role.
    if user.is_superuser:
        role = "admin"

    elif HotelManagerProfile.objects.filter(user=user).exists():
        role = "hotel_manager"

    elif StaffProfile.objects.filter(user=user).exists():
        role = "staff"

    elif user.is_staff:
        role = "admin"

    elif StudentProfile.objects.filter(user=user).exists():
        role = "student"

    else:
        return Response({
            "status": "error",
            "message": "Your account does not have an approved portal role."
        }, status=403)

    token, created = Token.objects.get_or_create(user=user)

    return Response({
        "status": "success",
        "message": "Login successful.",
        "token": token.key,
        "role": role,
        "user": {
            "id": user.id,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
    })
