# New Domain Setup Guide

Use after the owner selects a domain **and** obtains VPS access. Do not run these steps against an unknown host.

## Prerequisites

- Approved primary domain (and optional `www` / staging)
- Linux VPS with SSH key auth
- DNS control for the new domain only
- This release package from `D:\HouseThat_Deployment\…`

## Steps

1. Point DNS A/AAAA for the new domain to the VPS (after server is ready).
2. Transfer package sections securely (SCP/SFTP/rsync). Keep `02_private` off public disks where possible.
3. Create app user + directories; extract `01_application_source`.
4. Create venv; `pip install -r requirements-prod.txt`.
5. Copy `04_env_templates/.env.example` → server `.env`; set secrets + **new** hosts/CSRF.
6. Create PostgreSQL role/DB; set `DATABASE_URL`.
7. `migrate` then import approved data (`docs/POSTGRESQL_MIGRATION_GUIDE.md`). Prefer sanitized staging first.
8. Unpack media into `MEDIA_ROOT`; verify counts vs manifest.
9. `collectstatic --noinput`.
10. Install Gunicorn systemd unit from `05_deploy_templates`.
11. Install Nginx from `nginx.app.conf.example` with the **new** `server_name`.
12. Private staging: basic auth + `X-Robots-Tag: noindex` until acceptance.
13. Issue TLS for the new domain; then enable SSL redirect / secure cookies; only then raise HSTS.
14. Update `Site.domain` to the new hostname.
15. Configure SMTP if password-reset / MFA email is required.
16. Enable CRM automation timer only after approval (in-app notifications; no WhatsApp/SMS).
17. Install backup scripts; verify restore on a scratch database.
18. Run acceptance: public pages, CRM login/MFA, compare RERA-only, sector CMS, property/showcase URLs.
19. Content/compliance gate (`PRODUCTION_LAUNCH_CHECKLIST.md`) before public launch.
20. Keep local SQLite as the offline source of truth until cutover is signed off.

## Do not

- Reuse old domain assumptions from historical Phase 5 docs without replacing them
- Wildcard `ALLOWED_HOSTS`
- Expose Gunicorn or PostgreSQL publicly
- Push Git remotes as a deployment requirement
