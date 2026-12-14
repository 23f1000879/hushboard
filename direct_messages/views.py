import uuid
from datetime import timedelta

from asgiref.sync import async_to_sync
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, F, OuterRef, Q, Subquery, TextField, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.throttle import throttle_post
from forum.models import ThreadAlias

from .forms import MessageEditForm, MessageForm
from .models import Conversation, Message
from .realtime import notify_users, socket_token


def membership(user):
    return Conversation.objects.filter(Q(first__user=user) | Q(second__user=user)).select_related(
        "first__thread", "second"
    )


def announce(chat):
    async_to_sync(notify_users)(chat.first.user_id, chat.second.user_id)


def render_inbox(request, chat=None, form=None):
    latest = Message.objects.filter(conversation=OuterRef("pk")).annotate(
        preview=Case(
            When(deleted_at__isnull=False, then=Value("Message deleted")),
            default=F("body"), output_field=TextField(),
        )
    ).order_by("-pk")
    chats = membership(request.user).annotate(
        latest_body=Subquery(latest.values("preview")[:1]),
    ).order_by("-updated_at", "-pk")
    inbox_page = Paginator(chats, 30).get_page(request.GET.get("inbox_page"))
    rows = []
    for item in inbox_page:
        viewer, peer = item.participants(request.user.pk)
        rows.append({"chat": item, "peer": peer, "incoming": item.requested_by_id != viewer.pk})

    context = {"inbox_page": inbox_page, "chats": rows, "socket_token": socket_token(request.user)}
    if chat:
        viewer, peer = chat.participants(request.user.pk)
        history = Paginator(chat.messages.select_related("author").order_by("-pk"), 30).get_page(
            request.GET.get("page")
        )
        context.update(
            chat=chat, viewer=viewer, peer=peer, history=history, incoming=chat.requested_by_id != viewer.pk,
            form=form if form is not None else MessageForm(initial={"client_id": uuid.uuid4()}),
            chat_url=reverse("messages_conversation", args=[chat.pk]),
        )
    return render(request, "direct_messages/inbox.html", context)


@never_cache
@login_required
@require_GET
def inbox(request):
    return render_inbox(request)


@never_cache
@login_required
@require_GET
def conversation(request, conversation_id):
    return render_inbox(request, get_object_or_404(membership(request.user), pk=conversation_id))


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@throttle_post("dm_request", 12)
def start(request, thread_id, alias_id):
    peer = get_object_or_404(
        ThreadAlias.objects.filter(thread_id=thread_id, thread__visible=True)
        .filter(Q(thread__author_id=F("user_id")) | Q(replies__visible=True, replies__deleted_at__isnull=True))
        .exclude(user=request.user).select_related("thread").distinct(),
        pk=alias_id,
    )
    viewer = ThreadAlias.objects.filter(thread_id=thread_id, user=request.user).first()
    if viewer:
        first_id, second_id = sorted((viewer.pk, peer.pk))
        existing = Conversation.objects.filter(first_id=first_id, second_id=second_id).first()
        if existing:
            return redirect("messages_conversation", conversation_id=existing.pk)

    if request.method == "POST":
        with transaction.atomic():
            viewer = viewer or ThreadAlias.assign(peer.thread, request.user)
            first_id, second_id = sorted((viewer.pk, peer.pk))
            chat, created = Conversation.objects.get_or_create(
                first_id=first_id, second_id=second_id, defaults={"requested_by": viewer}
            )
        if created:
            async_to_sync(notify_users)(viewer.user_id, peer.user_id)
        return redirect("messages_conversation", conversation_id=chat.pk)

    return render(request, "direct_messages/start.html", {"peer": peer})


@never_cache
@login_required
@require_POST
def respond(request, conversation_id):
    action = request.POST.get("action")
    changed = False
    with transaction.atomic():
        chat = get_object_or_404(membership(request.user).select_for_update(of=("self",)), pk=conversation_id)
        viewer, _ = chat.participants(request.user.pk)
        if chat.status == Conversation.Status.PENDING and action == "accept" and chat.requested_by_id != viewer.pk:
            chat.status = Conversation.Status.ACCEPTED
            changed = True
        elif chat.status != Conversation.Status.CLOSED and action == "close":
            chat.status = Conversation.Status.CLOSED
            changed = True
        if changed:
            chat.save(update_fields=["status", "updated_at"])
    if changed:
        announce(chat)
    return redirect("messages_conversation", conversation_id=chat.pk)


@never_cache
@login_required
@require_POST
def send(request, conversation_id):
    form = MessageForm(request.POST)
    posted = False
    with transaction.atomic():
        chat = get_object_or_404(membership(request.user).select_for_update(of=("self",)), pk=conversation_id)
        if chat.status != Conversation.Status.ACCEPTED:
            messages.error(request, "This chat is not open for messages.")
            return redirect("messages_conversation", conversation_id=chat.pk)
        if form.is_valid():
            viewer, _ = chat.participants(request.user.pk)
            if chat.messages.filter(author=viewer, client_id=form.cleaned_data["client_id"]).exists():
                return redirect("messages_conversation", conversation_id=chat.pk)
            recent = chat.messages.filter(author=viewer, created_at__gte=timezone.now() - timedelta(minutes=1))
            if recent.count() >= 30:
                form.add_error("body", "Wait a moment before sending another message.")
            else:
                Message.objects.create(conversation=chat, author=viewer, **form.cleaned_data)
                chat.save(update_fields=["updated_at"])
                posted = True
    if posted:
        announce(chat)
        return redirect("messages_conversation", conversation_id=chat.pk)
    return render_inbox(request, chat, form)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def change_message(request, conversation_id, message_id, *, deleting=False):
    chat = get_object_or_404(membership(request.user), pk=conversation_id)
    viewer, _ = chat.participants(request.user.pk)
    owned = chat.messages.filter(pk=message_id, author=viewer, deleted_at__isnull=True)
    target = get_object_or_404(owned)
    return_url = reverse("messages_conversation", args=[chat.pk], query=request.GET)
    form = None if deleting else MessageEditForm(
        request.POST if request.method == "POST" else None, initial={"body": target.body}
    )
    if request.method == "POST":
        if deleting:
            changed = owned.update(body="", deleted_at=timezone.now())
        elif form.is_valid():
            body = form.cleaned_data["body"]
            changed = owned.exclude(body=body).update(body=body, edited_at=timezone.now())
        else:
            changed = None
        if changed is not None:
            if changed:
                announce(chat)
            return redirect(return_url)
    return render(request, "forum/content_action.html", {
        "heading": "Delete message?" if deleting else "Edit message",
        "button_label": "Delete message" if deleting else "Save changes",
        "form": form, "return_url": return_url,
    })
