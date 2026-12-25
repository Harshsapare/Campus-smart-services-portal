
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import StaffProfile, StudentProfile, DEPARTMENT_CHOICES
from accounts.decorators import student_required
from .models import Notice


def get_publisher_role(user):
    if user.is_superuser:
        return "admin", None

    staff_profile = StaffProfile.objects.filter(user=user).first()
    if staff_profile:
        return "staff", staff_profile

    if user.is_staff:
        return "admin", None

    return None, None


def publisher_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("staff_login")

        role, profile = get_publisher_role(request.user)

        if role not in ("staff", "admin"):
            return redirect("login")

        request.publisher_role = role
        request.publisher_profile = profile

        return view_func(request, *args, **kwargs)

    wrapper.__name__ = view_func.__name__
    return login_required(wrapper)


def visible_notices_for_student(user):
    student = StudentProfile.objects.filter(user=user).first()

    if not student:
        return Notice.objects.none()

    return Notice.objects.filter(
        is_active=True
    ).filter(
        Q(audience="ALL") |
        Q(audience="DEPARTMENT", department=student.department)
    )


@student_required
def notice_list(request):
    student = StudentProfile.objects.filter(user=request.user).first()

    if not student:
        return render(
            request,
            "notices/student_notices/notice_list.html",
            {
                "department_count": 0,
                "all_count": 0,
            },
        )

    department_notices = Notice.objects.filter(
        is_active=True,
        audience="DEPARTMENT",
        department=student.department,
    )

    all_notices = Notice.objects.filter(
        is_active=True,
        audience="ALL",
    )

    return render(
        request,
        "notices/student_notices/notice_list.html",
        {
            "department_count": department_notices.count(),
            "all_count": all_notices.count(),
        },
    )

@student_required
def notice_category(request, category):
    student = StudentProfile.objects.filter(user=request.user).first()

    if not student:
        return redirect("notice_list")

    if category == "department":
        notices = Notice.objects.filter(
            is_active=True,
            audience="DEPARTMENT",
            department=student.department,
        )
        category_title = "Department Notices"

    elif category == "all":
        notices = Notice.objects.filter(
            is_active=True,
            audience="ALL",
        )
        category_title = "All Department Notices"

    else:
        return redirect("notice_list")

    notices = notices.select_related("created_by").order_by("-created_at")

    return render(
        request,
        "notices/student_notices/notice_category.html",
        {
            "notices": notices,
            "category": category,
            "category_title": category_title,
        },
    )


@student_required
def notice_detail(request, notice_id):
    notice = get_object_or_404(
        visible_notices_for_student(request.user).select_related("created_by"),
        id=notice_id,
    )

    category = request.GET.get("category", "")

    if category not in ("department", "all"):
        category = ""

    return render(
        request,
        "notices/student_notices/notice_detail.html",
        {
            "notice": notice,
            "category": category,
        },
    )


@publisher_required
def manage_notices(request):
    if request.publisher_role == "admin":
        notices = Notice.objects.all()
    else:
        notices = Notice.objects.filter(created_by=request.user)

    return render(
        request,
        "notices/staff_notices/manage_notices.html",
        {"notices": notices.order_by("-created_at")},
    )


@publisher_required
def create_notice(request):
    role = request.publisher_role
    profile = request.publisher_profile

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        content = request.POST.get("content", "").strip()
        audience = request.POST.get("audience", "ALL")
        department = request.POST.get("department", "").strip()
        notice_action = request.POST.get("notice_action", "publish")

        try:
            if not title or not content:
                raise ValueError(
                    "Please enter both the title and notice content."
                )

            if audience not in ("ALL", "DEPARTMENT"):
                raise ValueError("Invalid audience selection.")

            if notice_action not in ("publish", "draft"):
                raise ValueError("Invalid notice action.")

            if role == "staff":
                department = (
                    profile.department
                    if audience == "DEPARTMENT"
                    else None
                )

            if audience == "DEPARTMENT":
                if department not in dict(DEPARTMENT_CHOICES):
                    raise ValueError("Please select a valid department.")
            else:
                department = None

            notice = Notice(
                title=title,
                content=content,
                created_by=request.user,
                audience=audience,
                department=department,
                is_active=(notice_action == "publish"),
            )

            notice.full_clean()
            notice.save()

            if notice.is_active:
                messages.success(request, "Notice published successfully.")
            else:
                messages.success(request, "Notice saved as draft successfully.")

            return redirect("manage_notices")

        except (ValueError, ValidationError) as error:
            messages.error(request, str(error))

    return render(
        request,
        "notices/staff_notices/notice_form.html",
        {
            "action": "Create",
            "notice": None,
            "role": role,
            "staff_department": profile.department if profile else "",
            "departments": DEPARTMENT_CHOICES,
        },
    )


@publisher_required
def edit_notice(request, notice_id):
    notice = get_object_or_404(Notice, id=notice_id)

    if (
        request.publisher_role == "staff"
        and notice.created_by_id != request.user.id
    ):
        messages.error(request, "You can edit only notices you created.")
        return redirect("manage_notices")

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        content = request.POST.get("content", "").strip()
        audience = request.POST.get("audience", "ALL")
        department = request.POST.get("department", "").strip()
        notice_action = request.POST.get("notice_action", "publish")

        try:
            if not title or not content:
                raise ValueError(
                    "Please enter both the title and notice content."
                )

            if audience not in ("ALL", "DEPARTMENT"):
                raise ValueError("Invalid audience selection.")

            if notice_action not in ("publish", "draft"):
                raise ValueError("Invalid notice action.")

            if request.publisher_role == "staff":
                department = (
                    request.publisher_profile.department
                    if audience == "DEPARTMENT"
                    else None
                )

            if audience == "DEPARTMENT":
                if department not in dict(DEPARTMENT_CHOICES):
                    raise ValueError("Please select a valid department.")
            else:
                department = None

            notice.title = title
            notice.content = content
            notice.audience = audience
            notice.department = department
            notice.is_active = (notice_action == "publish")

            notice.full_clean()
            notice.save()

            if notice.is_active:
                messages.success(request, "Notice updated and published successfully.")
            else:
                messages.success(request, "Notice updated and saved as draft successfully.")

            return redirect("manage_notices")

        except (ValueError, ValidationError) as error:
            messages.error(request, str(error))

    return render(
        request,
        "notices/staff_notices/notice_form.html",
        {
            "action": "Update",
            "notice": notice,
            "role": request.publisher_role,
            "staff_department": (
                request.publisher_profile.department
                if request.publisher_profile else ""
            ),
            "departments": DEPARTMENT_CHOICES,
        },
    )


@publisher_required
@require_POST
def delete_notice(request, notice_id):
    notice = get_object_or_404(Notice, id=notice_id)

    if (
        request.publisher_role == "staff"
        and notice.created_by_id != request.user.id
    ):
        messages.error(request, "You can delete only notices you created.")
        return redirect("manage_notices")

    notice.delete()
    messages.success(request, "Notice deleted successfully.")

    return redirect("manage_notices")
