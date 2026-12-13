from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("account/", include("accounts.urls")),
    path("reports/", include("reports.urls")),
    path("messages/", include("direct_messages.urls")),
    path("", include("forum.urls")),
    path("staff/", admin.site.urls),
]
