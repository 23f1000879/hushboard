import uuid

from django.db import models


class Conversation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    first = models.ForeignKey("forum.ThreadAlias", on_delete=models.CASCADE, related_name="+")
    second = models.ForeignKey("forum.ThreadAlias", on_delete=models.CASCADE, related_name="+")
    requested_by = models.ForeignKey("forum.ThreadAlias", on_delete=models.CASCADE, related_name="+")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["first", "second"], name="dm_unique_alias_pair"),
            models.CheckConstraint(
                condition=models.Q(first_id__lt=models.F("second_id")), name="dm_ordered_alias_pair"
            ),
            models.CheckConstraint(
                condition=models.Q(requested_by_id=models.F("first_id")) | models.Q(
                    requested_by_id=models.F("second_id")
                ),
                name="dm_requester_is_participant",
            ),
        ]

    def participants(self, viewer_id):
        if self.first.user_id == viewer_id:
            return self.first, self.second
        if self.second.user_id == viewer_id:
            return self.second, self.first
        raise ValueError("User is not a participant in this conversation.")


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey("forum.ThreadAlias", on_delete=models.CASCADE, related_name="+")
    client_id = models.UUIDField(default=uuid.uuid4)
    body = models.TextField(max_length=2000)
    edited_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "author", "client_id"], name="dm_message_once_per_sender"
            ),
        ]
