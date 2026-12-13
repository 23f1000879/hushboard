from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from forum.models import Thread
from forum.views import listing

from .forms import ReportForm
from .models import Submission


@require_GET
def board(request):
    page = Paginator(
        listing().filter(is_report=True).order_by("-created_at", "-pk"), 20
    ).get_page(request.GET.get("page"))
    return render(request, "reports/board.html", {"threads": page})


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
    initial = {field: getattr(thread, field) for field in ReportForm.Meta.fields} if thread else {}
    form = ReportForm(data, initial=initial)
    if form.is_valid():
        item = form.save(commit=False)
        item.author = request.user
        item.thread = thread
        item.kind = Submission.Kind.EDIT if thread else Submission.Kind.REPORT
        if request.POST.get("confirm") == "1":
            try:
                with transaction.atomic():
                    item.save()
            except IntegrityError:
                if not thread or not Submission.objects.filter(
                    thread=thread, kind=Submission.Kind.EDIT, status=Submission.Status.PENDING
                ).exists():
                    raise
                form.add_error(None, "An edit for this report is already waiting for review.")
            else:
                return redirect("report_activity")
        elif request.POST.get("confirm") != "edit":
            return render(request, "reports/compose.html", {"form": form, "preview": item})
    return render(request, "reports/compose.html", {"form": form})
