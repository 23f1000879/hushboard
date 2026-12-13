import hashlib
import secrets

from django.contrib.auth import get_user_model, login
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import RecoveryForm, SignupForm, users_with_username
from .models import RecoveryCredential

User = get_user_model()


def recovery_digest(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@never_cache
@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("explore")
    continue_to = request.POST.get("next", request.GET.get("next", ""))
    if not continue_to.startswith("/") or not url_has_allowed_host_and_scheme(continue_to, allowed_hosts=set()):
        continue_to = ""
    form = SignupForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        code = secrets.token_urlsafe(32)
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=form.cleaned_data["username"], password=form.cleaned_data["password"]
                )
                RecoveryCredential.objects.create(user=user, digest=recovery_digest(code))
        except IntegrityError:
            if not users_with_username(form.cleaned_data["username"]).exists():
                raise
            form.add_error("username", "This username is unavailable.")
        else:
            login(request, user)
            return render(request, "accounts/recovery_code.html", {"code": code, "continue_to": continue_to})
    return render(request, "accounts/signup.html", {"form": form, "continue_to": continue_to})


@never_cache
@require_http_methods(["GET", "POST"])
def recover(request):
    data = request.POST if request.method == "POST" else None
    username = request.POST.get("username", "").strip().lower()[:32]
    user = users_with_username(username).filter(is_active=True).first() if data is not None else None
    form = RecoveryForm(user or User(username=username), data=data)
    if form.is_valid():
        old_digest = recovery_digest(form.cleaned_data["recovery_code"])
        new_code = secrets.token_urlsafe(32)
        with transaction.atomic():
            updated = RecoveryCredential.objects.filter(
                user_id=user.pk if user else None, digest=old_digest
            ).update(digest=recovery_digest(new_code))
            if updated:
                form.save()
        if updated:
            login(request, user)
            return render(request, "accounts/recovery_code.html", {"code": new_code})
        form.add_error(None, "That username and recovery code could not be verified.")
    return render(request, "accounts/recover.html", {"form": form})
