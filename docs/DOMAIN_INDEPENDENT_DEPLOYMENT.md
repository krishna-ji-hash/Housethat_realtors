# Domain-Independent Deployment

**Status:** Local packaging complete. **No domain attached. No remote deployment.**

This application is prepared for a **future** domain chosen by the owner. Templates use neutral placeholders (`example.com`) only.

## What is already domain-independent

| Area | Behaviour |
|------|-----------|
| Public/CRM page URLs | Built from the current request host (`build_absolute_uri`) |
| Sitemaps / robots / OG | Host comes from the live request / Sites framework |
| Django settings | `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` from env |
| Production fail-safes | `config/security.py` — no hardcoded public domain |
| Local Sites row | `django.contrib.sites` domain = `example.com` (placeholder) |
| Local SQLite | Unchanged; omit `DATABASE_URL` for SQLite |

## What you must set after choosing a domain

1. `DJANGO_ALLOWED_HOSTS` — explicit hosts only (no `*`)
2. `DJANGO_CSRF_TRUSTED_ORIGINS` — `https://…` origins
3. Nginx `server_name` + TLS certificate CN/SAN
4. `Site.domain` / `Site.name` in Django admin (or shell) to the new hostname
5. `DJANGO_DEFAULT_FROM_EMAIL` if using SMTP
6. Review CMS/DB content for any absolute URLs or contact emails stored in pages

## Environment variables

| Variable | Mandatory (prod) | Format / notes |
|----------|------------------|----------------|
| `DJANGO_ENV` | Yes | `production` |
| `DJANGO_SECRET_KEY` | Yes | ≥50 random chars |
| `DJANGO_DEBUG` | Yes | `0` |
| `DJANGO_ALLOWED_HOSTS` | Yes | comma-separated hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Yes if HTTPS cookies/redirect | `https://host` list |
| `DATABASE_URL` | Yes (prod) | `postgresql://…` |
| `DJANGO_SSL_REDIRECT` | Recommended | `1` after TLS works |
| `DJANGO_COOKIE_SECURE` | Recommended | `1` with HTTPS |
| `DJANGO_TRUST_PROXY` | Recommended | `1` behind Nginx |
| `DJANGO_HSTS_SECONDS` | Optional | `0` until HTTPS verified |
| `GUNICORN_BIND` / `GUNICORN_WORKERS` | Optional | defaults in `deploy/gunicorn.conf.py` |
| Email / SMTP vars | Optional until account-recovery email needed | see SMTP note |
| `GA_MEASUREMENT_ID` | Optional | keep empty until consent |

## CMS / database content flag

Do **not** auto-rewrite business content. After domain selection, manually review:

- Company contact blocks, legal pages, footer emails
- Any absolute `https://…` stored in SEO canonical overrides
- Builder / project external links

Brand name “HouseThat” in UI copy is branding, not infrastructure binding.

## Explicit non-bindings

This package does **not** configure `housethat.co.in`, staging subdomains, or any VPS IP.
