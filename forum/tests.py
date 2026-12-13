from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Thread, ThreadAlias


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
        self.assertNotContains(page, user.username)
        feed = self.client.get(reverse("explore"), {"q": "help"})
        self.assertContains(feed, alias.name)
        self.assertContains(feed, "1 reply")
        self.assertNotContains(feed, user.username)
        unanswered = self.client.get(reverse("explore"), {"sort": "unanswered"})
        self.assertNotContains(unanswered, first.title)
