# Hushboard

A mobile-friendly discussion board with private sign-in and conversation-specific aliases.

## Local setup

Use Python 3.12 or newer and Node.js with npm. In PowerShell:

```powershell
npm.cmd ci
npm.cmd run build
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
$env:DJANGO_DEBUG = '1'
.venv/Scripts/python manage.py migrate
.venv/Scripts/python -m uvicorn hushboard.asgi:application --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/. Local development uses SQLite by default. To use PostgreSQL, set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` and optionally `POSTGRES_HOST`, `POSTGRES_PORT` and `POSTGRES_SSLMODE`. Deployment also requires `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.

Run checks with `.venv/Scripts/python manage.py check` and tests with `.venv/Scripts/python manage.py test` while local development mode is enabled.

## Direct messages

Use **Message** on a discussion or comment to request a chat under the two aliases from that discussion. The recipient accepts before either person can send messages. The Messages section retains chat history and refreshes open pages when Socket.IO signals an update.

Run the app with Uvicorn for live delivery. If the connection drops, the Messages page periodically checks for updates.

## Moderation

Create a local staff account with `.venv/Scripts/python manage.py createsuperuser` and open http://127.0.0.1:8000/staff/. New bribery reports and replies publish immediately. The dashboard links to content, topics, accounts, and open flags. Staff can hide or restore flagged discussions or replies. Submissions from the previous approval workflow are still listed under **Submissions**. Give routine staff only the permissions needed for those queues.

## Hosting

Build the frontend with `npm run build`, then run `python manage.py collectstatic --noinput`. In production the ASGI app serves the collected files at `/static/`. Run one Uvicorn worker for live Socket.IO updates. Set up HTTPS, backups, and a policy for access logs and retention before public deployment. The app throttles account POST requests using short-lived hashes derived from the client address. If a proxy sits in front of Django, configure per-client rate limits at the trusted proxy as well. Restrict staff access separately.
