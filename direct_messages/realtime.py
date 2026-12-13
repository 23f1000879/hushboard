import asyncio
from importlib import import_module

import socketio
from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth import get_user
from django.core import signing
from django.http import HttpRequest
from django.http.cookie import parse_cookie

TOKEN_SALT = "hushboard-direct-messages"
sio = socketio.AsyncServer(async_mode="asgi", max_http_buffer_size=16_384)


def socket_token(user):
    return signing.dumps(user.pk, salt=TOKEN_SALT)


def session_matches(key, user_id):
    if not key:
        return False
    session_store = import_module(settings.SESSION_ENGINE).SessionStore
    request = HttpRequest()
    request.session = session_store(session_key=key)
    user = get_user(request)
    return user.is_active and user.pk == user_id


def room_for(user_id):
    return f"dm-user:{user_id}"


@sio.event
async def connect(sid, environ, auth):
    if not isinstance(auth, dict) or not isinstance(auth.get("token"), str):
        return False
    try:
        user_id = signing.loads(auth["token"], salt=TOKEN_SALT, max_age=8 * 60 * 60)
    except signing.BadSignature:
        return False

    cookies = parse_cookie(environ.get("HTTP_COOKIE", ""))
    session_key = cookies.get(settings.SESSION_COOKIE_NAME)
    if not await sync_to_async(session_matches)(session_key, user_id):
        return False
    await sio.save_session(sid, {"session_key": session_key, "user_id": user_id})
    await sio.enter_room(sid, room_for(user_id))


async def notify_users(*user_ids):
    sockets = {
        sid for user_id in user_ids for sid, _ in sio.manager.get_participants("/", room_for(user_id))
    }
    await asyncio.gather(*(_notify_socket(sid) for sid in sockets))


async def _notify_socket(sid):
    try:
        session = await sio.get_session(sid)
    except KeyError:
        return
    if await sync_to_async(session_matches)(session["session_key"], session["user_id"]):
        await sio.emit("messages:changed", to=sid)
    else:
        await sio.disconnect(sid)
