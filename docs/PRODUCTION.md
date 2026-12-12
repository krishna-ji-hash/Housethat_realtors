# HouseThat production readiness (Phase 16)

This file is an operations checklist. It does not deploy, migrate, or schedule jobs.

**Phase 5A (2026-12-12):** deployment templates and guides live under `deploy/` and `docs/PHASE_5A_PRODUCTION_READINESS.md`. Hostnames and cutover still require approval; nothing was deployed remotely.

Do not claim the live site is secure until HTTPS, secrets, backups, and a reviewed host configuration are in place.

## Environment variables

Set these on the host. Never commit real values.

| Variable | Production requirement |
|---|---|
| `DJANGO_ENV` | `production` |
| `DJANGO_DEBUG` | `0` (forced off when `DJANGO_ENV=production`) |
| `DJANGO_SECRET_KEY` | Random, at least 50 characters. Startup fails if missing. |
| `DJANGO_ALLOWED_HOSTS` | Real public hostnames only |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://` origins matching the live site |
| `DATABASE_URL` | PostgreSQL URL. SQLite is local-only. |
| `DJANGO_SSL_REDIRECT` | `1` only after the TLS terminator is verified |
| `DJANGO_COOKIE_SECURE` | Defaults on when SSL redirect is on |
| `DJANGO_TRUST_PROXY` | `1` only when a trusted reverse proxy sets `X-Forwarded-Proto` |
| `DJANGO_HSTS_SECONDS` | Start at `0`. After HTTPS is stable, try `86400`, then longer. |
| `DJANGO_HSTS_INCLUDE_SUBDOMAINS` | Keep `0` until every subdomain is on HTTPS |
| `DJANGO_HSTS_PRELOAD` | Keep `0` unless a human approves preload |
| `DJANGO_SESSION_SECONDS` | Default 28800 (8 hours) |
| `CRM_IDLE_TIMEOUT_SECONDS` | Default 1800 |
| `CRM_REQUIRE_MFA` | `True` recommended for Manager and Super Admin |
| Email SMTP vars | Required before live mail. Leave unset to avoid accidental send. |

Local development: omit `DJANGO_ENV` or set `development`, and keep `DJANGO_DEBUG=1`.

## Backup and restore (do not run against production from this repo)

### SQLite (local / emergency)

```powershell
# Backup
python manage.py backup_database
# or copy the file after stopping writers
Copy-Item db.sqlite3 backups\db-YYYYMMDD.sqlite3

# Restore (stops the app first)
Copy-Item backups\db-YYYYMMDD.sqlite3 db.sqlite3
```

Verify restore by opening the dashboard and checking lead / project counts. Do not restore over a live file while `runserver` is writing.

### PostgreSQL

```bash
# Backup
pg_dump --format=custom --file=housethat-YYYYMMDD.dump "$DATABASE_URL"

# Restore into an empty database only after approval
pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" housethat-YYYYMMDD.dump
```

Confirm restore with `SELECT COUNT(*)` on `realty_lead`, `realty_project`, and `auth_user`. Never restore onto production without a written rollback window.

## Migrations

Existing graphs (local):

- `crm`: 0001–0004
- `realty`: 0001–0047

Role maps sync on `post_migrate` via `crm.roles.ensure_roles`.

Production migrate only after backup, with `DJANGO_ENV=production`, and only with human approval:

```bash
python manage.py showmigrations
python manage.py migrate --plan
# apply only after approval
python manage.py migrate
```

## CRM automation scheduler (not installed)

`python manage.py crm_run_automation` is safe to run by hand. It uses a lock file under `backups/`, retries failed events, and sends **in-app** reminders only. It does not send SMS, WhatsApp, or email.

Do not enable a scheduler until a host is chosen.

**Linux cron (example only):**

```
*/15 * * * * /path/to/.venv/bin/python /path/to/manage.py crm_run_automation >> /path/to/backups/crm_automation.log 2>&1
```

**Windows Task Scheduler (example only):** Program `.venv\Scripts\python.exe`, arguments `manage.py crm_run_automation`, repeat every 15 minutes, start in the project folder.

**Unknown / PaaS host:** use the platform's recurring job (Worker, Scheduled Task, GitHub Action on a private runner). Do not assume cron exists.

Also run `python manage.py crm_cleanup` daily after approval.

## Static and media

Collect static files on the host (`python manage.py collectstatic`). Serve `STATIC_ROOT` and `MEDIA_ROOT` from the web server. Django does not serve them when `DEBUG` is off.

## Steps that require human approval

1. Issue a real `DJANGO_SECRET_KEY` and store it in the host secret manager.
2. Confirm TLS, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS`.
3. Enable `DJANGO_SSL_REDIRECT` and later HSTS.
4. Take a verified backup, then apply production migrations.
5. Enable the 15-minute automation job.
6. Turn on SMTP / WhatsApp only after privacy and consent review.
7. Deploy.
