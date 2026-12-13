from django.urls import path

from . import views

urlpatterns = [
    path("", views.board, name="reports"),
    path("share/", views.compose, name="share_report"),
    path("activity/", views.activity, name="report_activity"),
    path("<uuid:thread_id>/edit/", views.compose, name="edit_report"),
]
