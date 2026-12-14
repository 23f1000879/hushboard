from django.urls import path

from . import views

urlpatterns = [
    path("", views.explore, name="explore"),
    path("ask/", views.ask, name="ask"),
    path("topics/", views.topics, name="topics"),
    path("topics/new/", views.create_topic, name="create_topic"),
    path("saved/", views.saved, name="saved"),
    path("you/", views.you, name="you"),
    path("threads/<uuid:thread_id>/", views.thread, name="thread"),
    path("threads/<uuid:thread_id>/reply/", views.reply, name="reply"),
    path("threads/<uuid:thread_id>/bookmark/", views.bookmark, name="bookmark"),
    path("threads/<uuid:thread_id>/flag/", views.flag, name="flag_thread"),
    path("threads/<uuid:thread_id>/replies/<int:reply_id>/", views.reply_link, name="reply_link"),
    path("threads/<uuid:thread_id>/replies/<int:reply_id>/respond/", views.respond, name="respond"),
    path("threads/<uuid:thread_id>/replies/<int:reply_id>/flag/", views.flag, name="flag_reply"),
    path("threads/<uuid:thread_id>/replies/<int:reply_id>/edit/", views.change_reply, name="edit_reply"),
    path("threads/<uuid:thread_id>/replies/<int:reply_id>/delete/", views.change_reply, {"deleting": True}, name="delete_reply"),
]
