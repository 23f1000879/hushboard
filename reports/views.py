from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from forum.models import Thread, ThreadAlias
from forum.views import listing

from .forms import ReportForm
from .models import Submission


@require_GET
def board(request):
    page = Paginator(
        listing().filter(is_report=True).order_by("-active_at", "-pk"), 20
    ).get_page(request.GET.get("page"))
    previous_submissions = (
        request.user.is_authenticated and Submission.objects.filter(author=request.user).exists()
    )
    return render(request, "reports/board.html", {
        "threads": page, "previous_submissions": previous_submissions,
    })


@login_required
@require_GET
def activity(request):
    page = Paginator(Submission.objects.filter(author=request.user), 20).get_page(
        request.GET.get("page")
    )
    return render(request, "reports/activity.html", {"submissions": page})


@login_required
@require_http_methods(["GET", "POST"])
def compose(request, thread_id=None):
    thread = (
        get_object_or_404(Thread, pk=thread_id, is_report=True, visible=True, author=request.user)
        if thread_id else None
    )
    data = request.POST if request.method == "POST" else None
    form = ReportForm(data, instance=thread)
    if form.is_valid():
        with transaction.atomic():
            if thread is None:
                report = form.save(commit=False)
                report.author = request.user
                report.is_report = True
                report.save()
                ThreadAlias.assign(report, request.user)
            else:
                report = form.save(commit=False)
                report.save(update_fields=[*ReportForm.Meta.fields, "active_at"])
        return redirect("thread", thread_id=report.pk)
    return render(request, "reports/compose.html", {"form": form, "editing": thread is not None})
