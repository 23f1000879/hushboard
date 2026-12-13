from django import forms
from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UsernameField
from django.urls import reverse
from django.utils.decorators import method_decorator

from accounts.forms import users_with_username
from accounts.throttle import throttle_post
from forum.models import ContentFlag, Reply, Thread, Topic


class StaffLoginForm(AdminAuthenticationForm):
    username = UsernameField(
        label="Admin email or username",
        widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username", "autocapitalize": "none"}),
    )

    def clean(self):
        if "username" in self.cleaned_data:
            username = self.cleaned_data["username"]
            stored = users_with_username(username).values_list("username", flat=True).first()
            self.cleaned_data["username"] = stored or username
        return super().clean()


class HushboardAdminSite(AdminSite):
    site_header = "Hushboard staff"
    site_title = "Hushboard staff"
    index_title = "Dashboard"
    index_template = "admin/hushboard_dashboard.html"
    login_form = StaffLoginForm

    @method_decorator(throttle_post("staff_login", 12))
    def login(self, request, extra_context=None):
        return super().login(request, extra_context)

    def index(self, request, extra_context=None):
        cards = []
        configurations = [
            ("Open flags", "forum", "contentflag", ContentFlag.objects.filter(handled_at__isnull=True),
             "?handled_at__isnull=True"),
            ("Bribery reports", "forum", "thread", Thread.objects.filter(is_report=True),
             "?is_report__exact=1"),
            ("Questions", "forum", "thread", Thread.objects.filter(is_report=False),
             "?is_report__exact=0"),
            ("Replies", "forum", "reply", Reply.objects.all(), ""),
            ("Topics", "forum", "topic", Topic.objects.all(), ""),
            ("Accounts", "auth", "user", get_user_model().objects.all(), ""),
        ]
        for label, app, model, records, query in configurations:
            permission = f"{app}.view_{model}"
            if request.user.has_perm(permission) or request.user.has_perm(f"{app}.change_{model}"):
                url = reverse(f"{self.name}:{app}_{model}_changelist")
                cards.append({"label": label, "count": records.count(), "url": url + query})
        return super().index(request, {**(extra_context or {}), "dashboard_cards": cards})
