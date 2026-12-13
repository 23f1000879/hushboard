from datetime import timedelta
from functools import wraps

from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import RequestLimit

WINDOW_SECONDS = 600


def throttle_post(scope, limit):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method == "POST":
                now = timezone.now()
                window = int(now.timestamp()) // WINDOW_SECONDS
                client = request.META.get("REMOTE_ADDR", "unknown")
                digest = salted_hmac("hushboard-request-limit", f"{scope}:{window}:{client}").hexdigest()
                entry, created = RequestLimit.objects.get_or_create(
                    digest=digest, defaults={"started_at": now}
                )
                if created:
                    RequestLimit.objects.filter(
                        started_at__lt=now - timedelta(seconds=2 * WINDOW_SECONDS)
                    ).delete()
                if not RequestLimit.objects.filter(pk=entry.pk, count__lt=limit).update(
                    count=F("count") + 1
                ):
                    response = HttpResponse(
                        "Too many attempts. Wait a few minutes and try again.",
                        status=429,
                        content_type="text/plain",
                    )
                    response["Retry-After"] = str(WINDOW_SECONDS - int(now.timestamp()) % WINDOW_SECONDS)
                    response["Cache-Control"] = "no-store"
                    return response
            return view(request, *args, **kwargs)

        return wrapped

    return decorator
