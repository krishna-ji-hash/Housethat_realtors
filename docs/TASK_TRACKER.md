# HouseThat Local Development Task Tracker

Updated: 2026-12-11 (closure). Status: DONE | IN_PROGRESS | PENDING | BLOCKED | BUSINESS_DECISION | PRODUCTION_ONLY

## Phase A — Backup, Git, baseline
- [DONE] Local git repo (`main`)
- [DONE] `.gitignore` excludes secrets/DB/media/venv
- [DONE] Backup `backups/local-dev-20261211-161614/` (db + media)
- [DONE] Isolated restore verification script + copy
- [DONE] Local commits only (no push)

## Phase B — Public site / URLs
- [DONE] Canonical `/properties/<slug>/`; showcase `noindex,follow`
- [DONE] Compare/builder/CRM/mini card links → `get_absolute_url()`
- [DONE] Compare RERA-only preserved
- [DONE] Documented in `docs/PROJECT_URLS.md`
- [BUSINESS_DECISION] Optional hard 301 `/project/` → `/properties/` (not implemented; showcase distinct)

## Phase C — CRM / CMS
- [DONE] Disclaimer → CompanyPage CMS + seed migration 0048
- [DONE] AmenityCatalog CRUD + deactivate; project amenities via property editor kinds
- [DONE] Homepage testimonials: hide when empty
- [DONE] Team create/edit/password reset + activation guards
- [DONE] Lead schedule visit CTA (existing) verified
- [DONE] ArticleForm resolves legacy category → InsightCategory
- [DONE] Website CMS insights banners sync to InsightCategory heroes
- [DONE] Sector SiteSection-equivalent CMS on Location (hero, sections, gallery, SEO) — migration 0049

## Phase D — SEO / DB / Security
- [DONE] Canonical/noindex + schema type free-text fix
- [DONE] Sector SEO title/meta/canonical fields
- [PARTIAL] Full offensive security review (gates present; pen-test PRODUCTION_ONLY)
- [DONE] Isolated DB restore check

## Phase E — Responsive / performance
- [DONE] Public HTTP 200 smoke for major routes
- [DONE] CDP overflow sampling @ 360 (home/listing/detail/sector/compare = 0)
- [DONE] Screenshots under `backups/responsive-sweep-20261211/`
- [PARTIAL] Authenticated CRM deep viewport sweep (login verified; MFA blocks unattended staff UI)
- [DONE] Sector page amenity/FAQ/gallery prefetch

## Phase F — Full tests + report
- [DONE] Full `manage.py test` → **288 OK**
- [DONE] `manage.py check` → 0 issues
- [DONE] `makemigrations --check` clean
- [DONE] `LOCAL_READINESS_REPORT.md` closure update
