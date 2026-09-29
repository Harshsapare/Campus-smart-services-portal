from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from .models import Notice

@login_required
def notice_list(request):
    notices = Notice.objects.filter(is_active=True).order_by("-created_at")
    return render(request, "notices/notice_list.html", {"notices": notices})

@login_required
def notice_detail(request, notice_id):
    notice = get_object_or_404(Notice, id=notice_id, is_active=True)
    return render(request, "notices/notice_detail.html", {"notice": notice})