import os

import socketio
from django.conf import settings
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler
from django.core.asgi import get_asgi_application
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from direct_messages.realtime import sio

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "hushboard.settings")
django_app = get_asgi_application()
if settings.DEBUG:
    django_app = ASGIStaticFilesHandler(django_app)
else:
    django_app = Starlette(routes=[
        Mount(settings.STATIC_URL, app=StaticFiles(directory=settings.STATIC_ROOT)),
        Mount("/", app=django_app),
    ])
application = socketio.ASGIApp(sio, other_asgi_app=django_app)
