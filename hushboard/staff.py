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


STAFF_SECTIONS = (
    ("flags", "Open flags", "forum_contentflag", "?handled_at__isnull=True"),
    ("questions", "Questions", "forum_thread", "?is_report__exact=0"),
    ("reports", "Bribery reports", "forum_thread", "?is_report__exact=1"),
    ("replies", "Replies", "forum_reply", ""),
    ("topics", "Topics", "forum_topic", ""),
    ("accounts", "Accounts", "auth_user", ""),
)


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
    logout_template = "admin/hushboard_logged_out.html"

    @method_decorator(throttle_post("staff_login", 12))
    def login(self, request, extra_context=None):
        return super().login(request, extra_context)

    def each_context(self, request):
        context = super().each_context(request)
        if not context["has_permission"]:
            return context

        tools = [model for app in context["available_apps"] for model in app["models"]]
        permitted_urls = {model["admin_url"] for model in tools if model["admin_url"]}
        destinations = {}
        primary_urls = set()
        for key, label, model, query in STAFF_SECTIONS:
            url = reverse(f"{self.name}:{model}_changelist")
            if url not in permitted_urls:
                continue
            current = request.path.startswith(url)
            if key in {"questions", "reports"}:
                report_filter = request.GET.get("is_report__exact") == "1"
                current = current and report_filter == (key == "reports")
            destinations[key] = {"label": label, "url": url + query, "icon": key, "current": current}
            primary_urls.add(url)

        extra_tools = []
        for model in tools:
            url = model["admin_url"] or model["add_url"]
            if url and model["admin_url"] not in primary_urls:
                extra_tools.append({
                    "label": "Earlier submissions" if model["object_name"] == "Submission" else model["name"],
                    "url": url,
                    "current": request.path.startswith(url),
                })
        extra_tools.sort(key=lambda item: item["label"].casefold())
        context.update(
            staff_nav=destinations.values(),
            staff_overview_current=request.path == reverse(f"{self.name}:index"),
            extra_tools=extra_tools,
            extra_tools_current=any(item["current"] for item in extra_tools),
        )
        if context["staff_overview_current"]:
            context.update(self.dashboard_context(destinations))
        return context

    def dashboard_context(self, destinations):
        metrics = {
            "questions": Thread.objects.filter(is_report=False),
            "reports": Thread.objects.filter(is_report=True),
            "topics": Topic.objects.all(),
            "accounts": get_user_model().objects.all(),
        }
        context = {
            "overview": [
                {**link, "count": metrics[key].count()} for key, link in destinations.items() if key in metrics
            ]
        }
        if "flags" in destinations:
            open_flags = ContentFlag.objects.filter(handled_at__isnull=True)
            context.update(
                flags_url=destinations["flags"]["url"],
                open_flag_count=open_flags.count(),
                open_flags=open_flags.select_related("thread").order_by("created_at", "pk")[:4],
            )
        if "questions" in destinations:
            context.update(
                discussions_url=reverse(f"{self.name}:forum_thread_changelist"),
                recent_threads=Thread.objects.order_by("-created_at", "-pk")[:5],
            )
        return context
