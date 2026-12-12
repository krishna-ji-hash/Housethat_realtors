# Phase 5A — Local Production Readiness & Deployment Preparation

**Date:** 2026-12-12  
**Scope:** Prepare staging/production deployment artifacts locally. **No remote deployment. No DNS. No hosting purchase.**

## Baseline preserved

| Item | Value |
|------|--------|
| Application freeze commit | `eaddf5e` |
| Tag | `v1.0.0-local-stable` (unchanged) |
| Docs tip before this phase | `a4573c8` |
| Migration tip | `realty.0049_location_sector_cms` |
| Tests | **306 passed**, 0 failed, 0 skipped (re-verified 2026-12-12) |
| Phase 5A DB backup | `D:\HouseThat_Backups\HouseThat_Phase5A_DB_2026-12-12_11-05-20` |

## Existing production architecture discovered

Already present before Phase 5A:

- `config/security.py` — production fail-safes (`DJANGO_ENV=production`, strong `SECRET_KEY`, `ALLOWED_HOSTS`, CSRF origins).
- `config/settings.py` — env-driven SSL/cookies/HSTS/proxy, SQLite local / `DATABASE_URL` PostgreSQL, MFA, logging.
- `docs/PRODUCTION.md` — ops checklist.
- `deploy/crm_run_automation.cron.example` — inactive scheduler example.
- `psycopg` + `dj-database-url` in `requirements.txt`.

Local `runserver` remains the supported Windows development path.

## Classification summary

| Area | Status |
|------|--------|
| Production settings architecture | COMPLETE AND VERIFIED LOCALLY |
| Secret / env templates | CONFIGURATION PREPARED |
| PostgreSQL driver & settings path | COMPLETE AND VERIFIED LOCALLY |
| Live SQLite→Postgres data migration | REQUIRES HOSTING ACCESS / REQUIRES SERVER TESTING |
| Gunicorn template | CONFIGURATION PREPARED (REQUIRES SERVER TESTING) |
| Nginx template | CONFIGURATION PREPARED (REQUIRES SERVER TESTING) |
| Isolated `collectstatic` | COMPLETE AND VERIFIED LOCALLY (188 files) |
| Media transfer procedure | CONFIGURATION PREPARED |
| Staging architecture docs | CONFIGURATION PREPARED (REQUIRES USER APPROVAL for hostnames) |
| `check --deploy` | COMPLETE AND VERIFIED LOCALLY (HSTS warning expected while `DJANGO_HSTS_SECONDS=0`) |
| CRM automation timer templates | CONFIGURATION PREPARED (not activated) |
| External APIs | NOT APPLICABLE / disabled |
| Backup scripts | CONFIGURATION PREPARED |
| Monitoring/logging guidance | CONFIGURATION PREPARED |
| Content launch gate | REQUIRES CONTENT COMPLETION |
| Actual VPS/DNS/HTTPS cutover | REQUIRES HOSTING ACCESS |

## Local verification evidence

See `docs/phase5a/_raw/phase5a_checks.json` and `docs/phase5a/_raw/baseline_meta.json`.

- Production missing-secret failsafe: **OK**
- `manage.py check` / `makemigrations --check --dry-run`: **OK** (no pending migrations)
- `manage.py check --deploy` with throwaway production-like env: **1 warning** (HSTS not enabled — intentional until HTTPS proven)
- Isolated collectstatic: **188 files**, ~8.2 MB (output under gitignored `docs/phase5a/_raw/staticfiles_isolated/`)
- Gunicorn config import: **OK**
- Full suite `manage.py test`: **306 OK**
- Measured local media: **4486 files / ~980 MB**; DB ~2.1 MB
- Tag `v1.0.0-local-stable` still points at `eaddf5e` (unchanged)

## Files created / updated (Phase 5A)

**Deploy templates:** `requirements-prod.txt`, `deploy/gunicorn.conf.py`, `deploy/nginx.housethat.conf.example`, `deploy/housethat.service.example`, `deploy/crm-automation.*.example`, `deploy/backup_*.sh.example`, `deploy/env.*.example`, `.env.example` expanded.

**Docs:** `DEPLOYMENT_GUIDE.md`, `POSTGRESQL_MIGRATION_GUIDE.md`, `PRODUCTION_BACKUP_GUIDE.md`, `DEPLOYMENT_ROLLBACK.md`, `SERVER_REQUIREMENTS.md`, `PRODUCTION_LAUNCH_CHECKLIST.md`, this file.

## Exact requirements before Phase 5B

1. Hosting/VPS access approved and provisioned.
2. Confirmed hostnames (staging/production).
3. PostgreSQL instance + secrets vault.
4. TLS certificates path.
5. Content/compliance gate from Phase 3 (dummy inventory, RERA, legal pages).
6. Explicit approval to begin remote staging deployment (Phase 5B).

**Phase 5B status (2026-12-12):** local preflight done; remote work **BLOCKED — HOSTING ACCESS REQUIRED**. See `docs/PHASE_5B_STAGING_DEPLOYMENT.md`.

## Explicit non-claims

Templates ≠ deployed. PostgreSQL compatibility of drivers ≠ completed data migration. `check --deploy` locally ≠ live HTTPS verification.
