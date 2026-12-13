from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("account/", include("accounts.urls")),
    path("", TemplateView.as_view(template_name="explore.html"), name="explore"),
    path("staff/", admin.site.urls),
]
