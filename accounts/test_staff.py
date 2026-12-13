from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from forum.models import ContentFlag, Thread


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
        self.assertContains(page, "No flags waiting for review.")
        self.assertContains(page, "Bribery reports")
        for name in ("thread", "reply", "topic", "threadalias", "bookmark"):
            self.assertEqual(self.client.get(reverse(f"admin:forum_{name}_changelist")).status_code, 200)

    def test_dashboard_queue_respects_staff_permissions(self):
        user = get_user_model().objects.create_user("queue-moderator", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="view_contentflag"))
        flagged = Thread.objects.create(title="Flagged discussion", body="Example.", author=user)
        unflagged = Thread.objects.create(title="Unflagged discussion", body="Example.", author=user)
        flag = ContentFlag.objects.create(thread=flagged, reporter=user, reason=ContentFlag.Reason.SPAM)
        self.client.force_login(user)

        page = self.client.get(reverse("admin:index"))
        self.assertContains(page, "Flagged discussion")
        self.assertContains(page, reverse("admin:forum_contentflag_change", args=[flag.pk]))
        self.assertNotContains(page, "Recent discussions")
        self.assertNotContains(page, unflagged.title)
        self.assertNotContains(page, reverse("admin:auth_user_changelist"))

        flags_url = reverse("admin:forum_contentflag_changelist", query={"handled_at__isnull": "True"})
        self.assertContains(self.client.get(flags_url), "Flagged discussion")

    def test_group_pages_share_staff_navigation_with_permission_checks(self):
        user = get_user_model().objects.create_user("group-reader", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="view_group"))
        group = Group.objects.create(name="Discussion helpers")
        self.client.force_login(user)

        groups = reverse("admin:auth_group_changelist")
        for url in (groups, reverse("admin:auth_group_change", args=[group.pk])):
            page = self.client.get(url)
            self.assertContains(page, 'aria-label="Staff navigation"')
            self.assertContains(page, '<details class="staff-more" open>')
            self.assertContains(page, f'<a href="{groups}" aria-current="location">Groups</a>')
            self.assertNotContains(page, reverse("admin:auth_user_changelist"))

    def test_staff_sign_out_shows_clear_next_actions_and_ends_the_session(self):
        staff = get_user_model().objects.create_user("staff-signout", is_staff=True)
        self.client.force_login(staff)

        response = self.client.post(reverse("admin:logout"))

        self.assertTemplateUsed(response, "admin/hushboard_logged_out.html")
        self.assertContains(response, "You’re signed out")
        self.assertContains(response, reverse("admin:login"))
        self.assertContains(response, "Back to Hushboard")
        self.assertNotContains(response, 'aria-label="Staff navigation"')
        self.assertRedirects(
            self.client.get(reverse("admin:index")),
            reverse("admin:login", query={"next": reverse("admin:index")}),
        )
