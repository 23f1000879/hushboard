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
        open_flags = ContentFlag.objects.filter(handled_at__isnull=True)
        sections = [
            ("flags", "Open flags", "forum_contentflag", open_flags, "?handled_at__isnull=True"),
            ("questions", "Questions", "forum_thread", Thread.objects.filter(is_report=False), "?is_report__exact=0"),
            ("reports", "Bribery reports", "forum_thread", Thread.objects.filter(is_report=True), "?is_report__exact=1"),
            ("replies", "Replies", "forum_reply", Reply.objects.all(), ""),
            ("topics", "Topics", "forum_topic", Topic.objects.all(), ""),
            ("accounts", "Accounts", "auth_user", get_user_model().objects.all(), ""),
        ]
        apps = self.get_app_list(request)
        tools = [model for app in apps for model in app["models"]]
        permitted_urls = {model["admin_url"] for model in tools if model["admin_url"]}
        destinations = {}
        overview = []
        for key, label, model, records, query in sections:
            url = reverse(f"{self.name}:{model}_changelist")
            if url not in permitted_urls:
                continue
            link = {"label": label, "url": url + query, "icon": key}
            destinations[key] = link
            if key not in {"flags", "replies"}:
                overview.append({**link, "count": records.count()})

        primary_urls = {link["url"].partition("?")[0] for link in destinations.values()}
        extra_tools = [
            {"label": "Earlier submissions" if model["object_name"] == "Submission" else model["name"],
             "url": model["admin_url"] or model["add_url"]}
            for model in tools if model["admin_url"] not in primary_urls and (model["admin_url"] or model["add_url"])
        ]
        context = {
            "staff_nav": destinations.values(),
            "overview": overview,
            "extra_tools": extra_tools,
            "flags_url": destinations.get("flags", {}).get("url"),
            "discussions_url": reverse(f"{self.name}:forum_thread_changelist") if "questions" in destinations else None,
        }
        if "flags" in destinations:
            context["open_flag_count"] = open_flags.count()
            context["open_flags"] = open_flags.select_related("thread").order_by("created_at", "pk")[:4]
        if "questions" in destinations:
            context["recent_threads"] = Thread.objects.order_by("-created_at", "-pk")[:5]

        return super().index(request, {**(extra_context or {}), **context})
