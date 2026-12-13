# Hushboard

A mobile-friendly discussion board with private sign-in and conversation-specific aliases.

## Local setup

Use Python 3.12 or newer. In PowerShell:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
$env:DJANGO_DEBUG = '1'
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py runserver
```

Open http://127.0.0.1:8000/. Local development uses SQLite by default. To use PostgreSQL, set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` and optionally `POSTGRES_HOST`, `POSTGRES_PORT` and `POSTGRES_SSLMODE`. Deployment also requires `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.

Run checks with `.venv/Scripts/python manage.py check` and tests with `.venv/Scripts/python manage.py test` while local development mode is enabled.
