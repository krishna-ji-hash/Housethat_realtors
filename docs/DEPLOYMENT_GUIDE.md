# Deployment Guide — HouseThat Realtors

**Status:** Procedure prepared for a **future** Linux staging/production host. **Not executed remotely. No domain attached.**

Reuse existing `config.settings` + `config.security` env model. Local Windows continues to use:

```powershell
py manage.py runserver 0.0.0.0:8000
```

Domain-independent packaging: `docs/DOMAIN_INDEPENDENT_DEPLOYMENT.md`, `docs/FINAL_DEPLOYMENT_PACKAGE.md`.

## Environments (hostnames chosen later)

| Env | Placeholder host | Notes |
|-----|------------------|--------|
| Local | `127.0.0.1` | SQLite, DEBUG on |
| Staging | `staging.example.com` | Separate DB/media/secrets; basic auth + `X-Robots-Tag: noindex` |
| Production | `example.com` / `www.example.com` | PostgreSQL; MFA on for privileged CRM |

Replace `example.com` with the approved future domain only after selection. Do not bind historical brand domains in templates.

## Step-by-step (future host)

1. **Provision** Ubuntu LTS VPS; create non-root user `housethat`; SSH key only; firewall allow 22/80/443.
2. **OS deps:** Python 3.11+, build tools, `nginx`, `postgresql`, `certbot` (when ready).
3. **App tree:** `/var/www/housethat` — deploy code (rsync/git). Do not force-push.
4. **venv:** `python3 -m venv .venv && .venv/bin/pip install -r requirements-prod.txt`
5. **Env file:** copy `deploy/env.staging.example` or `deploy/env.production.example` → `/var/www/housethat/.env` (mode 600).
6. **PostgreSQL:** create role/db; set `DATABASE_URL`; never use production DB for staging.
7. **Migrate:** after backup — `python manage.py migrate` (see `POSTGRESQL_MIGRATION_GUIDE.md` for SQLite import).
8. **Media:** rsync preserving paths; verify counts/checksums (`PRODUCTION_BACKUP_GUIDE.md`).
9. **Static:** `python manage.py collectstatic --noinput`
10. **Gunicorn:** `deploy/housethat.service.example` → systemd; bind `127.0.0.1` only.
11. **Nginx:** `deploy/nginx.housethat.conf.example` — proxy + `/static/` + `/media/` only.
12. **Staging access:** HTTP basic auth + noindex header; separate upstream port if needed.
13. **HTTPS:** obtain certs; enable redirect; only then raise `DJANGO_HSTS_SECONDS`.
14. **CRM scheduler:** install timer templates only after approval; in-app notifications only.
15. **Backups:** install `backup_*.sh.example` to cron; off-server copy encrypted.
16. **Health:** `/` 200, `/dashboard/login/` 200, `manage.py check --deploy`, smoke CRM login.
17. **Staging UAT:** re-run business scenarios from Phase 4 against staging data.
18. **Production cutover:** only after content gate + staging sign-off (`PRODUCTION_LAUNCH_CHECKLIST.md`).
19. **Rollback:** `DEPLOYMENT_ROLLBACK.md`.
20. **Post-cutover:** monitor logs; do not enable WhatsApp/SMS/SMTP until approved.

## Ready vs needs host values

| Artifact | Ready locally | Needs host values |
|----------|---------------|-------------------|
| `deploy/gunicorn.conf.py` | Yes | bind/workers |
| `deploy/nginx*.example` | Yes | server_name, SSL paths, aliases |
| `deploy/*.service.example` | Yes | User/paths/EnvironmentFile |
| `deploy/env.*.example` | Placeholders | Real secrets/DB URL |
| `requirements-prod.txt` | Yes | Install on Linux |

## External integrations

Keep disabled: WhatsApp, SMS, Meta/Google ads APIs, AI telephony.

**SMTP note:** CRM password-reset uses Django email. Without SMTP, resets queue to console/fail silently depending on backend — document as **deployment prerequisite** before relying on self-service reset in production. Admin can still reset passwords in Team UI when authorized.
