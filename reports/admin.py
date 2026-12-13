from django.contrib import admin

from .models import Submission


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ["id", "kind", "title", "status", "created_at", "reviewed_at"]
    list_filter = ["status", "kind"]
    fields = ["kind", "status", "author", "thread", "title", "service", "region", "body", "created_at", "reviewer", "reviewed_at"]
    readonly_fields = fields
    actions = ["publish_selected", "decline_selected"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Publish selected submissions", permissions=["change"])
    def publish_selected(self, request, queryset):
        count = sum(item.decide(reviewer=request.user, publish=True) for item in queryset)
        self.message_user(request, f"Published {count} submissions.")

    @admin.action(description="Decline selected submissions", permissions=["change"])
    def decline_selected(self, request, queryset):
        count = sum(item.decide(reviewer=request.user, publish=False) for item in queryset)
        self.message_user(request, f"Declined {count} submissions.")
