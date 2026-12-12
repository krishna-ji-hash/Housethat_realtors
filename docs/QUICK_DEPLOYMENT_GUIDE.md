# Quick Deployment Guide

**Package status:** domain-independent, local only. **Not deployed.**

## What you need before go-live

1. New domain name (chosen by owner)
2. VPS IP + SSH access
3. This release folder under `D:\HouseThat_Deployment\`
4. Strong secrets (Django key, DB password, staging basic-auth)
5. Content/compliance sign-off for public launch

## Minimal path

| Step | Action |
|------|--------|
| 1 | Upload `01_application_source` + `03_media` + `05_deploy_templates` |
| 2 | Keep `02_private` offline until import |
| 3 | Install Python venv + `requirements-prod.txt` |
| 4 | Configure `.env` with **your** domain (see `.env.example`) |
| 5 | Create Postgres → migrate → import DB |
| 6 | Media + `collectstatic` |
| 7 | Gunicorn + Nginx + TLS |
| 8 | Staging UAT → production cutover approval |

## Replace these placeholders

- `example.com` / `www.example.com` / `staging.example.com`
- `REPLACE_WITH_50PLUS_RANDOM_CHARS_*`
- `APP_USER` / `APP_DB` passwords
- Nginx SSL paths
- `Site.domain` in Django

## Keep disabled until approved

WhatsApp, SMS, Meta/Google Ads, telephony, AI. SMTP only when password-reset email is required.

## Local development (unchanged)

```powershell
py manage.py runserver 0.0.0.0:8000
```

SQLite remains the local database when `DATABASE_URL` is unset.
