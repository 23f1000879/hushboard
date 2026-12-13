from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("sign-in/", LoginView.as_view(
        authentication_form=LoginForm, template_name="accounts/login.html"
    ), name="login"),
    path("sign-out/", LogoutView.as_view(next_page="explore"), name="logout"),
    path("recover/", views.recover, name="recover"),
]
