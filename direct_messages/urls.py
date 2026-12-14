from django.urls import path

from . import views

urlpatterns = [
    path("", views.inbox, name="messages_inbox"),
    path("start/<uuid:thread_id>/<int:alias_id>/", views.start, name="messages_start"),
    path("<uuid:conversation_id>/", views.conversation, name="messages_conversation"),
    path("<uuid:conversation_id>/respond/", views.respond, name="messages_respond"),
    path("<uuid:conversation_id>/send/", views.send, name="messages_send"),
    path("<uuid:conversation_id>/<int:message_id>/edit/", views.change_message, name="edit_message"),
    path("<uuid:conversation_id>/<int:message_id>/delete/", views.change_message, {"deleting": True}, name="delete_message"),
]
