from django.urls import path

from . import views

urlpatterns = [
    path("", views.explore, name="explore"),
    path("ask/", views.ask, name="ask"),
    path("saved/", views.saved, name="saved"),
    path("threads/<uuid:thread_id>/", views.thread, name="thread"),
    path("threads/<uuid:thread_id>/reply/", views.reply, name="reply"),
    path("threads/<uuid:thread_id>/bookmark/", views.bookmark, name="bookmark"),
]
