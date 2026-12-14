import secrets
import uuid

from django.conf import settings
from django.db import IntegrityError, models


class Topic(models.Model):
    slug = models.SlugField(primary_key=True, max_length=48, allow_unicode=True)
    name = models.CharField(max_length=48)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["name", "slug"]

    def __str__(self):
        return self.name


class Thread(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    topic = models.ForeignKey(Topic, on_delete=models.PROTECT, null=True, blank=True, db_column="topic")
    visible = models.BooleanField(default=True, db_index=True)
    is_report = models.BooleanField(default=False, db_index=True)
    service = models.CharField(max_length=80, blank=True)
    region = models.CharField(max_length=80, blank=True)
    title = models.CharField(max_length=160)
    body = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    active_at = models.DateTimeField(auto_now=True, db_index=True)

    def __str__(self):
        return self.title


SYMBOLS = {"Echo": "◐", "Orbit": "◇", "Slate": "▪", "Signal": "⠿", "Nova": "✦", "Cinder": "▲"}


class ThreadAlias(models.Model):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="aliases")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=24)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["thread", "user"], name="one_alias_per_thread_user"),
            models.UniqueConstraint(fields=["thread", "name"], name="unique_alias_inside_thread"),
        ]

    def __str__(self):
        return self.name

    @property
    def symbol(self):
        return SYMBOLS[self.name.split()[0]]

    @classmethod
    def assign(cls, thread, user):
        for attempt in range(5):
            name = f"{secrets.choice(tuple(SYMBOLS))} {secrets.randbelow(100000):05}"
            try:
                alias, _ = cls.objects.get_or_create(thread=thread, user=user, defaults={"name": name})
                return alias
            except IntegrityError:
                if not cls.objects.filter(thread=thread, name=name).exists() or attempt == 4:
                    raise


class Reply(models.Model):
    visible = models.BooleanField(default=True)
    alias = models.ForeignKey(ThreadAlias, on_delete=models.CASCADE, related_name="replies")
    in_reply_to = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="responses"
    )
    body = models.TextField()
    edited_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]


class Bookmark(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "thread"], name="one_bookmark_per_user_thread")
        ]


class ContentFlag(models.Model):
    class Reason(models.TextChoices):
        HARASSMENT = "harassment", "Harassment"
        IDENTIFYING = "identifying", "Identifying details"
        SPAM = "spam", "Spam"
        OTHER = "other", "Other"

    thread = models.ForeignKey(Thread, on_delete=models.CASCADE)
    reply = models.ForeignKey(Reply, on_delete=models.CASCADE, null=True, blank=True)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reason = models.CharField(max_length=12, choices=Reason.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["thread", "reporter"], condition=models.Q(reply__isnull=True),
                name="unique_thread_flag_per_reporter",
            ),
            models.UniqueConstraint(fields=["reply", "reporter"], name="unique_reply_flag_per_reporter"),
        ]
