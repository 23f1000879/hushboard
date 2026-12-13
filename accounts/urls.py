from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm
from .throttle import throttle_post

urlpatterns = [
    path("signup/", throttle_post("signup", 8)(views.signup), name="signup"),
    path("sign-in/", throttle_post("login", 12)(LoginView.as_view(
        authentication_form=LoginForm, template_name="accounts/login.html"
    )), name="login"),
    path("sign-out/", LogoutView.as_view(next_page="explore"), name="logout"),
    path("recover/", throttle_post("recovery", 8)(views.recover), name="recover"),
]
