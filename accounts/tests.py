from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import RecoveryCredential


class AccountTests(TestCase):
    def test_username_only_signup_login_and_single_use_recovery(self):
        password = "violet-dusk:walks-into-47"
        response = self.client.post(reverse("signup"), {"username": "Somebody", "password": password, "confirm_password": password})
        code = response.context["code"]
        user = get_user_model().objects.get(username="somebody")
        self.assertEqual(user.email, "")
        self.assertNotEqual(RecoveryCredential.objects.get(user=user).digest, code)
        self.assertIn("no-store", response.headers["Cache-Control"])

        self.client.post(reverse("logout"))
        response = self.client.post(reverse("login"), {"username": "SOMEBODY", "password": password})
        self.assertRedirects(response, reverse("explore"))
        self.client.post(reverse("logout"))

        reset = {"username": "SoMeBoDy", "recovery_code": code,
                 "new_password1": "long-silver-orbit-415!", "new_password2": "long-silver-orbit-415!"}
        response = self.client.post(reverse("recover"), reset)
        self.assertNotEqual(response.context["code"], code)
        user.refresh_from_db()
        self.assertTrue(user.check_password(reset["new_password1"]))

        response = self.client.post(reverse("recover"), reset)
        self.assertContains(response, "could not be verified")

    def test_login_attempts_are_limited_per_client_and_route(self):
        for _ in range(12):
            response = self.client.post(reverse("login"), {"username": "a_user"})
            self.assertEqual(response.status_code, 200)
        response = self.client.post(reverse("login"), {"username": "a_user"})
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertEqual(self.client.post(reverse("recover"), {}).status_code, 200)
        self.assertEqual(self.client.post(reverse("login"), {}, REMOTE_ADDR="127.0.0.2").status_code, 200)

    def test_signup_requires_matching_passwords(self):
        password = "violet-dusk:walks-into-47"
        for confirmation in ("", password.upper()):
            page = self.client.post(reverse("signup"), {
                "username": "Echo", "password": password, "confirm_password": confirmation,
            })
            self.assertIn("confirm_password", page.context["form"].errors)
        self.assertFalse(get_user_model().objects.exists())

    def test_username_capitalization_never_creates_a_second_account(self):
        users = get_user_model().objects
        password = "violet-dusk:walks-into-47"
        users.create_user("Echo", password=password)
        for username in ("echo", "ECHO"):
            page = self.client.post(reverse("signup"), {
                "username": username, "password": password, "confirm_password": password,
            })
            self.assertContains(page, "This username is unavailable.")
        with self.assertRaises(IntegrityError), transaction.atomic():
            users.create_user("eChO", password=password)
        self.assertEqual(users.count(), 1)
        response = self.client.post(reverse("login"), {"username": "eCHO", "password": password})
        self.assertRedirects(response, reverse("explore"))

    def test_signup_continues_to_requested_page_after_recovery_code(self):
        signup = reverse("signup")
        ask = reverse("ask")
        response = self.client.get(signup, {"next": "//example.com/ask/"})
        self.assertNotContains(response, 'name="next"')
        response = self.client.get(signup, {"next": ask})
        self.assertContains(response, f'name="next" value="{ask}"')
        password = "violet-dusk:walks-into-47"
        response = self.client.post(signup, {
            "username": "continuing", "password": password, "confirm_password": password, "next": ask,
        })
        self.assertContains(response, f'href="{ask}">Continue</a>')
