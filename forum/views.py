from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.postgres.search import SearchVector
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Count, F, FilteredRelation, Q
from django.db.models.functions import Substr
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import CommentEditForm, FlagForm, ReplyForm, ThreadForm, TopicForm
from .models import Bookmark, ContentFlag, Reply, Thread, ThreadAlias, Topic

REPLIES_PER_PAGE = 40


def listing():
    return Thread.objects.filter(visible=True).annotate(
        author_alias=FilteredRelation("aliases", condition=Q(aliases__user_id=F("author_id"))),
        excerpt=Substr("body", 1, 171),
        reply_count=Count("aliases__replies", filter=Q(aliases__replies__visible=True, aliases__replies__deleted_at__isnull=True), distinct=True),
    ).values("id", "topic_id", "topic__name", "title", "excerpt", "author_alias__name", "reply_count", "created_at", "active_at", "is_report", "service", "region")


@require_GET
def explore(request):
    requested_topic = request.GET.get("topic", "")[:48]
    selected_topic = Topic.objects.filter(pk=requested_topic).first() if requested_topic else None
    topic = selected_topic.pk if selected_topic else ""
    sort = request.GET.get("sort", "active")
    query = request.GET.get("q", "").strip()[:120]
    threads = listing().filter(is_report=False)
    if selected_topic:
        threads = threads.filter(topic=selected_topic)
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
        "threads": page, "topic": topic, "sort": sort, "query": query,
        "topics": Topic.objects.filter(pk__in={"life", "work", "tech", topic}),
        "ask_form": ThreadForm(initial={"topic": topic}) if request.user.is_authenticated else None,
        "unanswered": listing().filter(is_report=False, reply_count=0).order_by("-created_at")[:3],
        "recent_reports": listing().filter(is_report=True).order_by("-created_at")[:2],
    })


@require_GET
def topics(request):
    query = request.GET.get("q", "").strip()[:48]
    matches = Topic.objects.filter(name__icontains=query) if query else Topic.objects.all()
    page = Paginator(matches, 24).get_page(request.GET.get("page"))
    return render(request, "forum/topics.html", {"topics": page, "query": query})


@login_required
@require_http_methods(["GET", "POST"])
def create_topic(request):
    form = TopicForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        name = form.cleaned_data["name"]
        topic, created = Topic.objects.get_or_create(
            slug=slugify(name, allow_unicode=True), defaults={"name": name, "created_by": request.user}
        )
        if not created:
            form.add_error("name", "That topic already exists. Choose it from the topics page.")
        else:
            messages.success(request, "Topic created. You can ask the first question.")
            return redirect(reverse("explore", query={"topic": topic.pk}))
    return render(request, "forum/create_topic.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def ask(request):
    form = ThreadForm(
        request.POST if request.method == "POST" else None,
        initial={"topic": request.GET.get("topic", "")[:48]},
    )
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
    return render_thread(request, item, ReplyForm(thread=item))


def visible_replies(thread):
    return Reply.objects.filter(alias__thread=thread, visible=True)


@require_GET
def reply_link(request, thread_id, reply_id):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    replies = visible_replies(item)
    target = get_object_or_404(replies, pk=reply_id)
    preceding = replies.filter(
        Q(created_at__lt=target.created_at) | Q(created_at=target.created_at, pk__lt=target.pk)
    ).count()
    page = preceding // REPLIES_PER_PAGE + 1
    return redirect(reverse(
        "thread", kwargs={"thread_id": item.pk}, query={"page": page} if page > 1 else None,
        fragment=f"reply-{target.pk}",
    ))


@login_required
@require_GET
def respond(request, thread_id, reply_id):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    target = get_object_or_404(visible_replies(item).select_related("alias"), pk=reply_id, deleted_at__isnull=True)
    return render_thread(request, item, ReplyForm(thread=item, initial={"in_reply_to": target}), target)


def render_thread(request, item, form, target=None):
    replies = visible_replies(item).select_related("alias", "in_reply_to__alias")
    page = Paginator(replies, REPLIES_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "forum/thread.html", {
        "thread": item,
        "author_alias": item.aliases.get(user_id=item.author_id),
        "replies": page,
        "form": form,
        "reply_target": target,
        "bookmarked": request.user.is_authenticated and Bookmark.objects.filter(
            thread=item, user=request.user
        ).exists(),
    })


@login_required
@require_POST
def reply(request, thread_id):
    item = get_object_or_404(Thread, pk=thread_id, visible=True)
    form = ReplyForm(request.POST, thread=item)
    if form.is_valid():
        with transaction.atomic():
            alias = ThreadAlias.assign(item, request.user)
            posted = Reply.objects.create(alias=alias, **form.cleaned_data)
            Thread.objects.filter(pk=item.pk).update(active_at=timezone.now())
        return redirect("reply_link", thread_id=item.pk, reply_id=posted.pk)
    return render_thread(request, item, form, form.cleaned_data.get("in_reply_to"))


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


@never_cache
@login_required
@require_GET
def you(request):
    viewer = request.user
    replies = Reply.objects.filter(visible=True, deleted_at__isnull=True, alias__thread__visible=True)
    comments = replies.filter(alias__user=viewer)
    incoming = replies.exclude(alias__user=viewer).filter(
        Q(in_reply_to__isnull=True, alias__thread__author=viewer)
        | Q(in_reply_to__visible=True, in_reply_to__deleted_at__isnull=True, in_reply_to__alias__user=viewer,
            in_reply_to__alias__thread_id=F("alias__thread_id"))
    )
    posts = Thread.objects.filter(visible=True, author=viewer)
    saved_threads = Bookmark.objects.filter(user=viewer, thread__visible=True)
    sections = {
        "replies": ("Replies to you", incoming),
        "comments": ("Your comments", comments),
        "posts": ("Your posts", posts),
        "saved": ("Saved discussions", saved_threads),
    }
    tab = request.GET.get("tab", "replies")
    if tab not in sections:
        tab = "replies"

    if tab in {"comments", "replies"}:
        items = sections[tab][1].select_related("alias__thread", "in_reply_to").order_by("-created_at", "-pk")
    elif tab == "posts":
        items = listing().filter(author=viewer).order_by("-created_at", "-pk")
    else:
        items = listing().filter(pk__in=saved_threads.values("thread_id")).order_by("-active_at", "-pk")

    return render(request, "forum/you.html", {
        "tab": tab,
        "active_label": sections[tab][0],
        "items": Paginator(items, 15).get_page(request.GET.get("page")),
        "sections": [
            {"key": key, "label": label, "count": queryset.count()}
            for key, (label, queryset) in sections.items()
        ],
    })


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
        get_object_or_404(Reply, pk=reply_id, alias__thread=item, visible=True, deleted_at__isnull=True)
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


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def change_reply(request, thread_id, reply_id, *, deleting=False):
    owned = Reply.objects.filter(
        pk=reply_id, alias__thread_id=thread_id, alias__thread__visible=True,
        alias__user=request.user, visible=True, deleted_at__isnull=True,
    )
    target = get_object_or_404(owned)
    return_url = reverse("reply_link", args=[thread_id, target.pk])
    form = None if deleting else CommentEditForm(
        request.POST if request.method == "POST" else None, initial={"body": target.body}
    )
    if request.method == "POST":
        if deleting:
            owned.update(body="", deleted_at=timezone.now())
            return redirect(return_url)
        if form.is_valid():
            body = form.cleaned_data["body"]
            owned.exclude(body=body).update(body=body, edited_at=timezone.now())
            return redirect(return_url)
    return render(request, "forum/content_action.html", {
        "heading": "Delete comment?" if deleting else "Edit comment",
        "button_label": "Delete comment" if deleting else "Save changes",
        "form": form, "return_url": return_url,
    })
