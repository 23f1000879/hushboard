from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class StaffDashboardTests(TestCase):
    def test_email_sign_in_and_permission_boundaries(self):
        users = get_user_model().objects
        member = users.create_user("ordinary-member")
        staff = users.create_superuser(
            username="local-staff@example.test", email="local-staff@example.test",
            password="dashboard-test-only-4!",
        )

        dashboard = reverse("admin:index")
        self.client.force_login(member)
        self.assertRedirects(self.client.get(dashboard), reverse("admin:login", query={"next": dashboard}))
        self.client.logout()

        response = self.client.post(reverse("admin:login"), {
            "username": staff.username.upper(), "password": "dashboard-test-only-4!", "next": dashboard,
        })
        self.assertRedirects(response, dashboard)
        page = self.client.get(dashboard)
        self.assertContains(page, "Open flags")
        self.assertContains(page, "Bribery reports")
        for name in ("thread", "reply", "topic", "threadalias", "bookmark"):
            self.assertEqual(self.client.get(reverse(f"admin:forum_{name}_changelist")).status_code, 200)
