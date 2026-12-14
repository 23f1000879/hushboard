import uuid

from asgiref.sync import async_to_sync
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from forum.models import Reply, Thread, ThreadAlias

from .models import Conversation, Message
from .realtime import connect, socket_token


class DirectMessageTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.requester = users.create_user("private_requester")
        self.recipient = users.create_user("private_recipient")
        self.outsider = users.create_user("private_outsider")
        self.thread = Thread.objects.create(author=self.recipient, title="A public question", body="Question")
        self.recipient_alias = ThreadAlias.assign(self.thread, self.recipient)
        self.start = reverse("messages_start", args=[self.thread.pk, self.recipient_alias.pk])

    def test_messages_are_members_only_and_require_recipient_acceptance(self):
        self.client.force_login(self.requester)
        self.client.post(self.start)
        chat = Conversation.objects.get()
        detail = reverse("messages_conversation", args=[chat.pk])
        respond = reverse("messages_respond", args=[chat.pk])
        send = reverse("messages_send", args=[chat.pk])
        payload = {"body": "This is private chat text.", "client_id": uuid.uuid4()}

        self.client.post(self.start)
        self.assertEqual(Conversation.objects.count(), 1)
        self.client.post(respond, {"action": "accept"})
        self.client.post(send, payload)
        self.assertFalse(Message.objects.exists())

        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.post(respond, {"action": "accept"}).status_code, 404)
        self.assertEqual(self.client.post(send, payload).status_code, 404)

        self.client.force_login(self.recipient)
        self.assertContains(self.client.get(reverse("messages_inbox")), "New chat request")
        self.client.post(respond, {"action": "accept"})
        self.client.force_login(self.requester)
        self.client.post(send, payload)
        self.client.post(send, payload)
        self.assertEqual(Message.objects.count(), 1)

        self.client.force_login(self.recipient)
        response = self.client.get(detail)
        self.assertContains(response, payload["body"])
        self.assertNotContains(response, self.requester.username)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.client.post(respond, {"action": "close"})
        self.client.post(send, {"body": "Another message", "client_id": uuid.uuid4()})
        self.assertEqual(Message.objects.count(), 1)
        self.assertNotContains(self.client.get(reverse("thread", args=[self.thread.pk])), payload["body"])

    def test_hidden_and_cross_thread_aliases_cannot_receive_new_requests(self):
        invisible = ThreadAlias.assign(self.thread, self.outsider)
        Reply.objects.create(alias=invisible, body="Hidden comment", visible=False)
        self.client.force_login(self.requester)
        self.assertEqual(
            self.client.post(reverse("messages_start", args=[self.thread.pk, invisible.pk])).status_code, 404
        )
        unrelated = Thread.objects.create(author=self.outsider, title="Another question", body="Question")
        self.assertEqual(
            self.client.post(reverse("messages_start", args=[unrelated.pk, self.recipient_alias.pk])).status_code, 404
        )
        self.assertFalse(Conversation.objects.exists())

    def test_socket_rejects_tokens_without_the_matching_django_session(self):
        handler = async_to_sync(connect)
        token = socket_token(self.requester)
        self.assertFalse(handler("no-cookie", {}, {"token": token}))
        self.client.force_login(self.recipient)
        cookie = self.client.cookies[settings.SESSION_COOKIE_NAME].OutputString().split(";", 1)[0]
        self.assertFalse(handler("wrong-cookie", {"HTTP_COOKIE": cookie}, {"token": token}))


    def test_only_message_author_can_edit_or_delete_and_peers_see_the_marker(self):
        self.client.force_login(self.requester)
        self.client.post(self.start)
        chat = Conversation.objects.get()
        detail = reverse("messages_conversation", args=[chat.pk])
        self.client.force_login(self.recipient)
        self.client.post(reverse("messages_respond", args=[chat.pk]), {"action": "accept"})
        self.client.force_login(self.requester)
        self.client.post(reverse("messages_send", args=[chat.pk]), {"body": "Original message", "client_id": uuid.uuid4()})
        message = Message.objects.get()
        edit = reverse("edit_message", args=[chat.pk, message.pk])
        delete = reverse("delete_message", args=[chat.pk, message.pk])

        self.client.force_login(self.recipient)
        self.assertEqual(self.client.post(edit, {"body": "Unauthorized"}).status_code, 404)
        self.assertEqual(self.client.post(delete).status_code, 404)
        self.assertNotContains(self.client.get(detail), delete)
        self.client.force_login(self.requester)
        self.client.post(edit, {"body": "Revised message"})
        self.client.force_login(self.recipient)
        self.assertContains(self.client.get(detail), "Edited")
        self.assertContains(self.client.get(detail), "Revised message")
        self.client.force_login(self.requester)
        self.client.get(delete)
        message.refresh_from_db()
        self.assertIsNone(message.deleted_at)
        self.client.post(delete)
        self.client.force_login(self.recipient)
        response = self.client.get(detail)
        self.assertContains(response, f"This message was deleted by {message.author.name}.")
        self.assertNotContains(response, "Revised message")
        self.assertContains(self.client.get(reverse("messages_inbox")), "Message deleted")
        message.refresh_from_db()
        self.assertEqual(message.body, "")
        self.assertIsNotNone(message.deleted_at)
