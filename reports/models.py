from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from forum.models import Reply, Thread, ThreadAlias


class Submission(models.Model):
    class Kind(models.TextChoices):
        REPORT = "report", "New report"
        EDIT = "edit", "Report edit"
        REPLY = "reply", "Report reply"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Published"
        DECLINED = "declined", "Declined"

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    thread = models.ForeignKey(Thread, null=True, blank=True, on_delete=models.CASCADE)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    title = models.CharField(max_length=160, blank=True)
    service = models.CharField(max_length=80, blank=True)
    region = models.CharField(max_length=80, blank=True)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="reviewed_submissions",
    )

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(
            fields=["thread"], condition=models.Q(status="pending", kind="edit"),
            name="one_pending_edit_per_bribery_report",
        )]

    @transaction.atomic
    def decide(self, *, reviewer, publish):
        now = timezone.now()
        updated = Submission.objects.filter(pk=self.pk, status=self.Status.PENDING).update(
            status=self.Status.APPROVED if publish else self.Status.DECLINED,
            reviewed_at=now, reviewer=reviewer,
        )
        if not updated or not publish:
            return bool(updated)
        if self.kind == self.Kind.REPORT:
            thread = Thread.objects.create(
                author=self.author, title=self.title, body=self.body, is_report=True,
                service=self.service, region=self.region,
            )
            ThreadAlias.assign(thread, self.author)
            Submission.objects.filter(pk=self.pk).update(thread=thread)
        elif self.kind == self.Kind.EDIT:
            Thread.objects.filter(pk=self.thread_id, is_report=True, author=self.author).update(
                title=self.title, service=self.service, region=self.region, body=self.body, active_at=now
            )
        else:
            alias = ThreadAlias.assign(self.thread, self.author)
            Reply.objects.create(alias=alias, body=self.body)
            Thread.objects.filter(pk=self.thread_id).update(active_at=now)
        return True
