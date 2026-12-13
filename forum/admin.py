from django.contrib import admin
from django.db import transaction
from django.utils import timezone

from .models import ContentFlag, Reply, Thread


@admin.register(ContentFlag)
class ContentFlagAdmin(admin.ModelAdmin):
    list_display = ["id", "reason", "created_at", "handled_at"]
    list_filter = ["reason", "handled_at"]
    fields = ["reason", "target_title", "target_text", "created_at", "handled_at"]
    readonly_fields = fields
    actions = ["hide_selected", "dismiss_selected", "restore_selected"]

    @admin.display(description="Discussion")
    def target_title(self, obj):
        return obj.thread.title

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
