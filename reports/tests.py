from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from forum.models import Thread

from .models import Submission


class PublicationTests(TestCase):
    def test_reports_edits_and_replies_publish_immediately(self):
        users = get_user_model().objects
        author = users.create_user("private_reporter")
        reader = users.create_user("private_reader")
        self.client.force_login(author)
        data = {"title": "Cash requested during a stop", "service": "Traffic stop",
                "region": "", "body": "An officer asked me for cash."}

        self.client.post(reverse("share_report"), data)
        report = Thread.objects.get(is_report=True)
        report_url = reverse("thread", args=[report.pk])
        self.assertContains(self.client.get(reverse("reports")), data["title"])
        self.assertNotContains(self.client.get(report_url), author.username)

        edit_url = reverse("edit_report", args=[report.pk])
        self.client.post(edit_url, {**data, "body": "An updated account."})
        self.assertContains(self.client.get(report_url), "An updated account.")

        self.client.force_login(reader)
        self.assertEqual(self.client.post(edit_url, data).status_code, 404)
        self.client.post(reverse("reply", args=[report.pk]), {"body": "A follow-up."})
        self.client.logout()
        response = self.client.get(report_url)
        self.assertContains(response, "A follow-up.")
        self.assertNotContains(response, reader.username)
        self.assertFalse(Submission.objects.exists())

    def test_previous_pending_submissions_remain_private(self):
        author = get_user_model().objects.create_user("older_reporter")
        Submission.objects.create(
            author=author, kind=Submission.Kind.REPORT, title="Previous private submission",
            body="A private account", service="Permits",
        )
        self.assertNotContains(self.client.get(reverse("reports")), "Previous private submission")
        self.client.force_login(author)
        self.assertContains(self.client.get(reverse("report_activity")), "Previous private submission")
