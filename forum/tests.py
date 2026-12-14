from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import ContentFlag, Reply, Thread, ThreadAlias, Topic


class DiscussionTests(TestCase):
    def test_thread_replies_use_one_alias_and_public_pages_hide_login_name(self):
        user = get_user_model().objects.create_user("private_testing_name")
        self.client.force_login(user)
        for title in ("How do I ask for help?", "Where should I start?"):
            self.client.post(reverse("ask"), {"topic": "work", "title": title, "body": "I am new here."})
        first, second = list(Thread.objects.order_by("created_at"))
        self.client.post(reverse("reply", args=[first.pk]), {"body": "Thanks for reading."})
        alias = ThreadAlias.objects.get(thread=first, user=user)
        self.assertNotEqual(alias.name, ThreadAlias.objects.get(thread=second, user=user).name)

        self.client.logout()
        page = self.client.get(reverse("thread", args=[first.pk]))
        self.assertContains(page, alias.name, count=2)
        self.assertContains(page, "Author", count=2)
        self.assertContains(page, "Sign in to reply")
        self.assertNotContains(page, user.username)
        feed = self.client.get(reverse("explore"), {"q": "help"})
        self.assertContains(feed, alias.name)
        self.assertContains(feed, "1 reply")
        self.assertNotContains(feed, user.username)
        unanswered = self.client.get(reverse("explore"), {"sort": "unanswered"})
        self.assertNotContains(unanswered, first.title)

    def test_staff_can_hide_and_restore_flagged_content(self):
        user = get_user_model().objects.create_user("flagging_user")
        staff = get_user_model().objects.create_superuser("forum_staff", password="test-only")
        self.client.force_login(user)
        self.client.post(reverse("ask"), {"topic": "life", "title": "Sample question", "body": "Sample body"})
        item = Thread.objects.get()
        path = reverse("thread", args=[item.pk])

        for _ in range(2):
            self.client.post(reverse("flag_thread", args=[item.pk]), {"reason": "spam"})
        flag = ContentFlag.objects.get()
        self.client.force_login(staff)
        endpoint = reverse("admin:forum_contentflag_changelist")
        self.client.post(endpoint, {"action": "hide_selected", "_selected_action": str(flag.pk)})
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertNotContains(self.client.get(reverse("explore"), {"q": "sample"}), item.title)
        self.client.post(endpoint, {"action": "restore_selected", "_selected_action": str(flag.pk)})
        self.assertContains(self.client.get(path), item.title)

    def test_reply_pagination_links_return_to_the_thread_after_validation_error(self):
        user = get_user_model().objects.create_user("reply_reader")
        self.client.force_login(user)
        self.client.post(reverse("ask"), {"topic": "life", "title": "A busy discussion", "body": "Question"})
        thread = Thread.objects.get()
        alias = ThreadAlias.objects.get(thread=thread, user=user)
        Reply.objects.bulk_create([Reply(alias=alias, body=f"Reply {number}") for number in range(41)])

        thread_url = reverse("thread", args=[thread.pk])
        reply_url = reverse("reply", args=[thread.pk])
        response = self.client.post(f"{reply_url}?page=2", {"body": ""})
        self.assertContains(response, f'href="{thread_url}?page=1"')
        self.assertContains(response, f'action="{reply_url}?page=2#reply-form"')
        self.assertContains(response, "This field is required.")

    def test_member_created_topic_can_be_used_for_questions(self):
        create_url = reverse("create_topic")
        self.assertEqual(self.client.get(create_url).status_code, 302)
        user = get_user_model().objects.create_user("topic_creator")
        self.client.force_login(user)
        result = self.client.post(create_url, {"name": "Game Design"})
        self.assertRedirects(result, reverse("explore", query={"topic": "game-design"}))
        topic = Topic.objects.get(pk="game-design")
        self.assertEqual(topic.created_by, user)
        duplicate = self.client.post(create_url, {"name": "GAME   DESIGN"})
        self.assertContains(duplicate, "That topic already exists.")

        self.client.post(reverse("ask"), {
            "topic": topic.pk, "title": "Where should I start?", "body": "I want to build a game.",
        })
        self.assertEqual(Thread.objects.get().topic, topic)
        self.assertContains(self.client.get(reverse("topics"), {"q": "game"}), topic.name)
        self.assertContains(self.client.get(reverse("explore"), {"topic": topic.pk}), "Where should I start?")

    def test_direct_reply_uses_same_visible_discussion_and_has_a_permalink(self):
        users = get_user_model().objects
        author = users.create_user("first_author")
        participant = users.create_user("participant")
        first = Thread.objects.create(author=author, title="First discussion", body="Question")
        second = Thread.objects.create(author=author, title="Second discussion", body="Question")
        first_alias = ThreadAlias.assign(first, author)
        other_alias = ThreadAlias.assign(second, author)
        original = Reply.objects.create(alias=first_alias, body="An original comment")
        invalid_target = Reply.objects.create(alias=other_alias, body="Different discussion")
        self.client.force_login(participant)

        self.assertContains(self.client.get(reverse("respond", args=[first.pk, original.pk])), "Replying to")
        reply_url = reverse("reply", args=[first.pk])
        response = self.client.post(reply_url, {"body": "Wrong thread", "in_reply_to": invalid_target.pk})
        self.assertContains(response, "That comment is no longer available to reply to.")

        response = self.client.post(reply_url, {"body": "Direct response", "in_reply_to": original.pk}, follow=True)
        posted = Reply.objects.get(body="Direct response")
        self.assertEqual(posted.in_reply_to, original)
        self.assertEqual(response.redirect_chain[-1][0], reverse("thread", args=[first.pk], fragment=f"reply-{posted.pk}"))
        self.assertContains(response, "Direct response")


    def test_only_comment_author_can_edit_or_delete_and_marker_keeps_the_permalink(self):
        users = get_user_model().objects
        owner = users.create_user("comment_owner")
        other = users.create_superuser("other_staff", password="test-only")
        thread = Thread.objects.create(author=other, title="Editable comment thread", body="Question")
        ThreadAlias.assign(thread, other)
        alias = ThreadAlias.assign(thread, owner)
        comment = Reply.objects.create(alias=alias, body="Original copy")
        edit = reverse("edit_reply", args=[thread.pk, comment.pk])
        delete = reverse("delete_reply", args=[thread.pk, comment.pk])
        discussion = reverse("thread", args=[thread.pk])

        self.client.force_login(other)
        self.assertEqual(self.client.post(edit, {"body": "Unauthorized"}).status_code, 404)
        self.assertEqual(self.client.post(delete).status_code, 404)
        self.assertNotContains(self.client.get(discussion), edit)
        self.client.force_login(owner)
        self.client.post(edit, {"body": "Revised copy"})
        self.assertContains(self.client.get(discussion), "Edited")
        self.assertContains(self.client.get(discussion), "Revised copy")
        self.client.get(delete)
        comment.refresh_from_db()
        self.assertIsNone(comment.deleted_at)
        self.client.post(delete)
        comment.refresh_from_db()
        self.assertEqual(comment.body, "")
        self.assertIsNotNone(comment.deleted_at)
        self.assertContains(self.client.get(discussion), f"This comment was deleted by {alias.name}.")
        self.assertNotContains(self.client.get(discussion), "Revised copy")
        self.assertEqual(self.client.get(reverse("reply_link", args=[thread.pk, comment.pk])).status_code, 302)
        self.assertEqual(self.client.post(edit, {"body": "Restore attempt"}).status_code, 404)
        self.assertEqual(self.client.get(reverse("respond", args=[thread.pk, comment.pk])).status_code, 404)
