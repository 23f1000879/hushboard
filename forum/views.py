from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.postgres.search import SearchVector
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Count, F, FilteredRelation, Q
from django.db.models.functions import Substr
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from reports.models import Submission

from .forms import FlagForm, ReplyForm, ThreadForm
from .models import Bookmark, ContentFlag, Reply, Thread, ThreadAlias, Topic


def listing():
    return Thread.objects.filter(visible=True).annotate(
        author_alias=FilteredRelation("aliases", condition=Q(aliases__user_id=F("author_id"))),
        excerpt=Substr("body", 1, 171),
        reply_count=Count("aliases__replies", filter=Q(aliases__replies__visible=True), distinct=True),
    ).values("id", "topic", "title", "excerpt", "author_alias__name", "reply_count", "created_at", "active_at", "is_report", "service", "region")


@require_GET
def explore(request):
    topic = request.GET.get("topic", "")
    sort = request.GET.get("sort", "active")
    query = request.GET.get("q", "").strip()[:120]
    threads = listing().filter(is_report=False)
    if topic in Topic.values:
        threads = threads.filter(topic=topic)
    if query:
        if connection.vendor == "postgresql":
            threads = threads.annotate(search=SearchVector("title", "body", config="simple")).filter(search=query)
        else:
            threads = threads.filter(Q(title__icontains=query) | Q(body__icontains=query))
    if sort == "unanswered":
        threads = threads.filter(reply_count=0)
    field = "-created_at" if sort in {"new", "unanswered"} else "-active_at"
    page = Paginator(threads.order_by(field, "-pk"), 20).get_page(request.GET.get("page"))
    return render(request, "explore.html", {
        "threads": page, "topic": topic, "sort": sort, "query": query, "topics": Topic.choices,
        "ask_form": ThreadForm(initial={"topic": topic}) if request.user.is_authenticated else None,
        "unanswered": listing().filter(is_report=False, reply_count=0).order_by("-created_at")[:3],
        "recent_reports": listing().filter(is_report=True).order_by("-created_at")[:2],
    })


@login_required
@require_http_methods(["GET", "POST"])
def ask(request):
    form = ThreadForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        with transaction.atomic():
            thread = form.save(commit=False)
            thread.author = request.user
            thread.save()
            ThreadAlias.assign(thread, request.user)
        return redirect("thread", thread_id=thread.pk)
    return render(request, "forum/ask.html", {"form": form})


@require_GET
def thread(request, thread_id):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    return render_thread(request, item, ReplyForm())


def render_thread(request, item, form):
    replies = Reply.objects.filter(alias__thread=item, visible=True).select_related("alias")
    page = Paginator(replies, 40).get_page(request.GET.get("page"))
    return render(request, "forum/thread.html", {
        "thread": item,
        "author_alias": item.aliases.get(user_id=item.author_id),
        "replies": page,
        "form": form,
        "bookmarked": request.user.is_authenticated and Bookmark.objects.filter(
            thread=item, user=request.user
        ).exists(),
    })


@login_required
@require_POST
def reply(request, thread_id):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    form = ReplyForm(request.POST)
    if form.is_valid():
        if item.is_report:
            Submission.objects.create(
                thread=item, author=request.user, kind=Submission.Kind.REPLY, body=form.cleaned_data["body"]
            )
            return redirect("report_activity")
        with transaction.atomic():
            alias = ThreadAlias.assign(item, request.user)
            Reply.objects.create(alias=alias, **form.cleaned_data)
            Thread.objects.filter(pk=item.pk).update(active_at=timezone.now())
        return redirect("thread", thread_id=item.pk)
    return render_thread(request, item, form)


@login_required
@require_POST
def bookmark(request, thread_id):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    marks = Bookmark.objects.filter(user=request.user, thread=item)
    if request.POST.get("remove") == "1":
        marks.delete()
    else:
        marks.get_or_create(user=request.user, thread=item)
    return redirect("thread", thread_id=item.pk)


@login_required
@require_GET
def saved(request):
    marks = Bookmark.objects.filter(user=request.user).values("thread_id")
    page = Paginator(listing().filter(pk__in=marks).order_by("-active_at", "-pk"), 20).get_page(
        request.GET.get("page")
    )
    return render(request, "forum/saved.html", {"threads": page})


@login_required
@require_http_methods(["GET", "POST"])
def flag(request, thread_id, reply_id=None):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    target_reply = (
        get_object_or_404(Reply, pk=reply_id, alias__thread=item, visible=True)
        if reply_id is not None else None
    )
    form = FlagForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        ContentFlag.objects.get_or_create(
            thread=item, reply=target_reply, reporter=request.user,
            defaults={"reason": form.cleaned_data["reason"]},
        )
        messages.success(request, "Your flag was sent to moderators.")
        return redirect("thread", thread_id=item.pk)
    return render(request, "forum/flag.html", {"form": form, "thread": item, "target_reply": target_reply})
