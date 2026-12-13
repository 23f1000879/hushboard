from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("account/", include("accounts.urls")),
    path("", include("forum.urls")),
    path("staff/", admin.site.urls),
]
