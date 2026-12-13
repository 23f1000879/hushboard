from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from forum.models import Thread

from .models import Submission


class PublicationTests(TestCase):
    def test_reports_edits_and_replies_stay_private_until_staff_publishes(self):
        user = get_user_model().objects.create_user("private_reporter")
        staff = get_user_model().objects.create_superuser("review_staff", password="test-only")
        self.client.force_login(user)
        data = {"title": "Cash requested during a stop", "service": "Traffic stop", "region": "",
                "body": "An officer asked me for cash."}
        response = self.client.post(reverse("share_report"), data)
        self.assertContains(response, "Preview your submission")
        self.assertFalse(Submission.objects.exists())
        self.client.post(reverse("share_report"), {**data, "confirm": "1"})
        submission = Submission.objects.get()
        self.assertFalse(Thread.objects.exists())
        self.assertNotContains(self.client.get(reverse("reports")), data["title"])

        self.client.force_login(staff)
        response = self.client.post(reverse("admin:reports_submission_changelist"), {
            "action": "publish_selected", "_selected_action": str(submission.pk),
        })
        self.assertEqual(response.status_code, 302)
        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.APPROVED)
        self.assertEqual(submission.reviewer, staff)
        report_url = reverse("thread", args=[submission.thread_id])
        self.assertContains(self.client.get(reverse("reports")), data["title"])
        self.assertContains(self.client.get(reverse("explore")), data["title"])
        self.assertNotContains(self.client.get(report_url), user.username)

        self.client.force_login(user)
        self.client.post(reverse("edit_report", args=[submission.thread_id]), {
            **data, "body": "An updated account.", "confirm": "1",
        })
        self.client.post(reverse("reply", args=[submission.thread_id]), {"body": "A follow-up."})
        page = self.client.get(report_url)
        self.assertContains(page, data["body"])
        self.assertNotContains(page, "An updated account.")
        self.assertNotContains(page, "A follow-up.")

        for item in Submission.objects.filter(status=Submission.Status.PENDING):
            self.assertTrue(item.decide(reviewer=staff, publish=True))
            self.assertFalse(item.decide(reviewer=staff, publish=True))
        page = self.client.get(report_url)
        self.assertContains(page, "An updated account.")
        self.assertContains(page, "A follow-up.", count=1)
