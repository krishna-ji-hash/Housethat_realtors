# Phase 5B — Secure VPS & Private Staging Deployment

**Date:** 2026-12-12  
**Remote execution status:** **BLOCKED — HOSTING ACCESS REQUIRED**  
**Phase 5C:** Not started.

## Verdict

Authorized VPS / SSH / staging hostname credentials were **not available** in the workspace, environment, agent stores, or repository. Per mandatory preflight rules, **no remote server changes**, DNS edits, or staging deployment were performed.

Local non-invasive preflight completed. Staging is **not** deployed.

## Baseline verified locally

| Item | Value |
|------|--------|
| HEAD (docs/deploy tip) | `9044ae6` |
| Deploy config commit | `d301091` |
| Stable app freeze | `eaddf5e` |
| Tag `v1.0.0-local-stable` | Still points at `eaddf5e` (unchanged) |
| Migration tip | `realty.0049_location_sector_cms` |
| `manage.py check` | OK |
| `makemigrations --check --dry-run` | No changes detected |
| Phase 5A templates | Present under `deploy/` + `requirements-prod.txt` |
| Local SQLite | Unchanged as working DB |
| Phase 5B DB backup | `D:\HouseThat_Backups\HouseThat_Phase5B_DB_2026-12-12_11-15-44` |
| Media snapshot | **4716** files / ~**975 MB** (growth vs Phase 5A; content entry ongoing) |
| SSH directory / keys on this workstation | **Not found** |
| `.env` with host secrets | **Absent** |
| Remote Git push | **Not performed** |

Evidence: `docs/phase5b/_raw/preflight_local.json`

## Access gate results

| Requirement | Status |
|-------------|--------|
| Authorized VPS hosting account | **MISSING** |
| Server IPv4 (and IPv6 if used) | **MISSING** |
| Confirmed Linux OS / version | **MISSING** |
| SSH host + non-root user | **MISSING** |
| SSH private key or secure auth method | **MISSING** |
| Explicit authorization for `staging.housethat.co.in` | **MISSING** (proposed only) |
| DNS management access for staging subdomain | **MISSING** |
| Permission to inspect existing Nginx/Postgres on host | **MISSING** |
| Staging Basic Auth credentials (to set) | **N/A until host exists** |
| Strong staging `DJANGO_SECRET_KEY` / DB password | **N/A until host exists** |

## Exact inputs required before remote Phase 5B can resume

Provide these out-of-band (do **not** commit secrets to Git):

1. **VPS IPv4** (and confirmation IPv6 is unused or ready).
2. **SSH** endpoint: `user@host`, port if not 22, and private key path or documented auth method.
3. Confirmation the operator may create `/srv/housethat/staging/` (or documented alternate paths) without touching live production paths.
4. Confirmation whether the VPS already runs Nginx/Postgres/other sites (conflict inventory).
5. Explicit approval of staging hostname: `staging.housethat.co.in` **or** an alternate.
6. Confirmation DNS A record for `staging` may be created pointing at that IP (apex/`www`/MX/SPF/DKIM/DMARC untouched).
7. Preferred staging Basic Auth username (password generated on host, not stored in Git).
8. Whether sanitized CMS-only data (no real lead PII / MFA secrets) is the mandated staging dataset — **recommended**.

## What was intentionally not done

- No VPS purchase or provisioning.
- No SSH connection attempts to guessed hosts.
- No DNS changes.
- No production website or apex DNS changes.
- No live PostgreSQL migration.
- No Gunicorn/Nginx installation on a remote host.
- No HTTPS/certbot on staging.
- No external messaging APIs.
- No Phase 5C / public cutover.
- No modification of stable tag or application business logic.

## Ready locally when access arrives

| Artifact | Ready |
|----------|--------|
| `deploy/env.staging.example` | Yes — placeholders |
| `deploy/gunicorn.conf.py` | Yes |
| `deploy/nginx.housethat.conf.example` | Yes — adapt `server_name` |
| `deploy/housethat.service.example` | Yes |
| `deploy/crm-automation.*.example` | Yes — keep inactive until approved |
| `requirements-prod.txt` | Yes |
| `docs/DEPLOYMENT_GUIDE.md` | Procedure prepared |
| `docs/POSTGRESQL_MIGRATION_GUIDE.md` | Procedure prepared |
| Sanitized staging dump | **Not yet produced** — create after dataset policy confirmation |

## Proposed DNS record (do not apply until authorized)

| Type | Name | Value |
|------|------|--------|
| A | `staging` | `<AUTHORIZED_VPS_IPV4>` |

Do not invent an IP. Do not change apex/`www`/mail records.

## Classification summary

| Area | Status |
|------|--------|
| Local preflight | COMPLETE AND VERIFIED LOCALLY |
| Remote VPS inspection | BLOCKED — HOSTING ACCESS REQUIRED |
| Staging directory / venv / Postgres | BLOCKED — HOSTING ACCESS REQUIRED |
| Data + media transfer to staging | BLOCKED — HOSTING ACCESS REQUIRED |
| Gunicorn / Nginx / HTTPS on staging | BLOCKED — HOSTING ACCESS REQUIRED |
| Staging Basic Auth + noindex | BLOCKED — HOSTING ACCESS REQUIRED |
| Staging acceptance UAT | BLOCKED — HOSTING ACCESS REQUIRED |
| Phase 5C production cutover | NOT STARTED (requires 5B + content gate) |

## Resume checklist (Phase 5B continuation)

After access is provided:

1. Verify SSH with a second session before firewall changes.
2. Inspect OS/CPU/RAM/disk/ports/existing sites.
3. Create isolated staging paths + non-root user permissions.
4. Transfer app at commit containing Phase 5A deploy files (at least `9044ae6` tip; app freeze `eaddf5e` + deploy commits).
5. Create staging Postgres + env (`DEBUG=False`, dedicated secrets).
6. `migrate` → sanitized `loaddata` → media rsync with counts/checksums.
7. `collectstatic` → Gunicorn systemd → Nginx vhost with Basic Auth + `X-Robots-Tag: noindex`.
8. DNS A for `staging` only → TLS → raise HSTS for staging host only after HTTPS OK.
9. Staging smoke + Phase 4 business scenarios on staging accounts.
10. Stop before Phase 5C unless separately approved.
