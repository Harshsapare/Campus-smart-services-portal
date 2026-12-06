
from django.shortcuts import get_object_or_404, render

from accounts.decorators import student_required
from .models import Notice


@student_required
def notice_list(request):
    notices = (
        Notice.objects
        .filter(is_active=True)
        .select_related("created_by")
        .order_by("-created_at")
    )

    return render(
        request,
        "notices/notice_list.html",
        {"notices": notices},
    )


@student_required
def notice_detail(request, notice_id):
    notice = get_object_or_404(
        Notice.objects.select_related("created_by"),
        id=notice_id,
        is_active=True,
    )

    return render(
        request,
        "notices/notice_detail.html",
        {"notice": notice},
    )
