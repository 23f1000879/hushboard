from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Bookmark, Reply, Thread, ThreadAlias


class ActivityDashboardTests(TestCase):
    def test_activity_is_private_and_shows_only_replies_addressed_to_viewer(self):
        users = get_user_model().objects
        viewer = users.create_user("private_viewer")
        other = users.create_user("private_responder")
        own = Thread.objects.create(author=viewer, title="My discussion", body="Post")
        another = Thread.objects.create(author=other, title="Another discussion", body="Post")
        hidden = Thread.objects.create(author=viewer, title="Hidden discussion", body="Hidden", visible=False)
        my_alias = ThreadAlias.assign(another, viewer)
        other_alias = ThreadAlias.assign(another, other)
        reply_to_post = Reply.objects.create(alias=ThreadAlias.assign(own, other), body="Reply on your post")
        my_comment = Reply.objects.create(alias=my_alias, body="My public comment")
        directed = Reply.objects.create(alias=other_alias, body="Directly to you", in_reply_to=my_comment)
        Reply.objects.create(alias=other_alias, body="Unrelated discussion comment")
        Reply.objects.create(alias=my_alias, body="Self reply", in_reply_to=my_comment)
        hidden_comment = Reply.objects.create(alias=my_alias, body="Hidden comment", visible=False)
        Reply.objects.create(alias=other_alias, body="Reply to hidden comment", in_reply_to=hidden_comment)
        Reply.objects.create(alias=other_alias, body="Hidden inbound reply", visible=False, in_reply_to=my_comment)
        Reply.objects.create(alias=ThreadAlias.assign(hidden, other), body="Reply on hidden discussion")
        Bookmark.objects.create(user=viewer, thread=another)
        Bookmark.objects.create(user=other, thread=own)

        dashboard = reverse("you")
        self.assertRedirects(self.client.get(dashboard), reverse("login", query={"next": dashboard}))
        self.client.force_login(viewer)
        response = self.client.get(dashboard, {"user": other.pk})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(len(response.context["items"].object_list), 2)
        self.assertCountEqual(response.context["items"].object_list, [reply_to_post, directed])
        self.assertEqual(
            {item["key"]: item["count"] for item in response.context["sections"]},
            {"replies": 2, "comments": 2, "posts": 1, "saved": 1},
        )
        self.assertContains(response, other_alias.name)
        self.assertContains(response, reverse("reply_link", args=[another.pk, directed.pk]))
        self.assertNotContains(response, other.username)
        self.assertContains(self.client.get(dashboard, {"tab": "comments"}), my_comment.body)
        self.assertContains(self.client.get(dashboard, {"tab": "posts"}), own.title)
        saved = self.client.get(dashboard, {"tab": "saved"})
        self.assertContains(saved, another.title)
        self.assertNotContains(saved, own.title)

        self.client.force_login(other)
        self.assertNotContains(self.client.get(dashboard), directed.body)

    def test_comment_permalink_targets_the_correct_page(self):
        user = get_user_model().objects.create_user("permalink_author")
        thread = Thread.objects.create(author=user, title="Long discussion", body="Post")
        alias = ThreadAlias.assign(thread, user)
        earlier = Reply.objects.bulk_create([Reply(alias=alias, body="Earlier comment") for _ in range(40)])
        earlier_pks = [item.pk for item in earlier]
        Reply.objects.filter(pk__in=earlier_pks).update(created_at=timezone.now())
        target = Reply.objects.create(alias=alias, body="Comment on page two")
        self.assertRedirects(
            self.client.get(reverse("reply_link", args=[thread.pk, target.pk])),
            reverse("thread", args=[thread.pk], query={"page": 2}, fragment=f"reply-{target.pk}"),
        )
