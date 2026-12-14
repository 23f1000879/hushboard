from django.contrib import admin
from django.db import transaction
from django.utils import timezone

from .models import Bookmark, ContentFlag, Reply, Thread, ThreadAlias, Topic


@admin.register(ContentFlag)
class ContentFlagAdmin(admin.ModelAdmin):
    list_display = ["target_title", "reason", "status", "created_at"]
    list_select_related = ["thread"]
    search_fields = ["thread__title", "reply__body"]
    list_filter = ["reason", "handled_at"]
    fields = ["reason", "reporter", "thread", "reply", "target_title", "target_text", "created_at", "handled_at"]
    readonly_fields = fields
    actions = ["hide_selected", "dismiss_selected", "restore_selected"]

    @admin.display(description="Discussion")
    def target_title(self, obj):
        return obj.thread.title

    @admin.display(description="Status", ordering="handled_at")
    def status(self, obj):
        return "Reviewed" if obj.handled_at else "Open"

    @admin.display(description="Content")
    def target_text(self, obj):
        return obj.reply.body if obj.reply_id else obj.thread.body

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Hide flagged content", permissions=["change"])
    def hide_selected(self, request, queryset):
        with transaction.atomic():
            Thread.objects.filter(pk__in=queryset.filter(reply__isnull=True).values("thread_id")).update(
                visible=False
            )
            Reply.objects.filter(pk__in=queryset.exclude(reply__isnull=True).values("reply_id")).update(
                visible=False
            )
            queryset.update(handled_at=timezone.now())

    @admin.action(description="Dismiss selected flags", permissions=["change"])
    def dismiss_selected(self, request, queryset):
        queryset.update(handled_at=timezone.now())

    @admin.action(description="Restore flagged content", permissions=["change"])
    def restore_selected(self, request, queryset):
        with transaction.atomic():
            Thread.objects.filter(pk__in=queryset.filter(reply__isnull=True).values("thread_id")).update(
                visible=True
            )
            Reply.objects.filter(pk__in=queryset.exclude(reply__isnull=True).values("reply_id")).update(
                visible=True
            )
            queryset.update(handled_at=timezone.now())


class ExistingRecordsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False


@admin.register(Thread)
class ThreadAdmin(ExistingRecordsAdmin):
    list_display = ["title", "topic", "is_report", "visible", "author", "created_at"]
    list_filter = ["is_report", "visible", "topic"]
    list_select_related = ["topic", "author"]
    search_fields = ["title", "body", "author__username"]
    readonly_fields = ["author", "is_report", "created_at", "active_at"]
    autocomplete_fields = ["topic"]


@admin.register(Reply)
class ReplyAdmin(ExistingRecordsAdmin):
    list_display = ["id", "alias", "visible", "created_at"]
    list_filter = ["visible", "created_at"]
    list_select_related = ["alias", "alias__thread"]
    search_fields = ["body", "alias__thread__title", "alias__user__username"]
    readonly_fields = ["alias", "in_reply_to", "created_at", "edited_at", "deleted_at"]

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return [*fields, "body"] if obj and obj.deleted_at else fields


@admin.register(Topic)
class TopicAdmin(ExistingRecordsAdmin):
    list_display = ["name", "slug", "created_by"]
    list_select_related = ["created_by"]
    search_fields = ["name", "slug"]
    readonly_fields = ["slug", "created_by"]


class ReadOnlyLinksAdmin(ExistingRecordsAdmin):
    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ThreadAlias)
class ThreadAliasAdmin(ReadOnlyLinksAdmin):
    list_display = ["name", "thread", "user"]
    list_select_related = ["thread", "user"]
    search_fields = ["name", "thread__title", "user__username"]


@admin.register(Bookmark)
class BookmarkAdmin(ReadOnlyLinksAdmin):
    list_display = ["id", "thread", "user"]
    list_select_related = ["thread", "user"]
    search_fields = ["thread__title", "user__username"]
