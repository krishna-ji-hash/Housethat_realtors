# HouseThat Local Development Task Tracker

Updated: 2026-12-11. Status: DONE | IN_PROGRESS | PENDING | BLOCKED | PRODUCTION_ONLY

## Phase A — Backup, Git, baseline
- [DONE] Local git repo (`main`)
- [DONE] `.gitignore` excludes secrets/DB/media/venv
- [DONE] Backup `backups/local-dev-20261211-161614/` (db + media)
- [DONE] Baseline tests recorded (281 / 20 fail / 4 err)
- [DONE] Local commits only for this workstream (no push)

## Phase B — Public site / URLs
- [DONE] Canonical `/properties/<slug>/`; showcase `noindex,follow`
- [DONE] Compare/builder/CRM/mini card links → `get_absolute_url()`
- [DONE] Compare RERA-only preserved
- [DONE] Sitemap section-test fixes
- [PENDING] Optional 301 `/project/` → `/properties/` (business decision)

## Phase C — CRM / CMS
- [DONE] Disclaimer → CompanyPage CMS + seed migration 0048
- [DONE] AmenityCatalog CRUD + deactivate
- [DONE] Homepage testimonials: hide when empty
- [DONE] Team create/edit/password reset
- [DONE] Lead schedule visit CTA (existing) verified
- [DONE] ArticleForm resolves legacy category → InsightCategory
- [DONE] Website CMS insights banners sync to InsightCategory heroes
- [PARTIAL] Sector SiteSection-level CMS beyond Location fields
- [PARTIAL] Full amenity→project picker UX

## Phase D — SEO / DB / Security
- [DONE] Canonical/noindex + schema type free-text fix
- [PARTIAL] Security: team gates present; full offensive review pending
- [PENDING] Optional orphan/index DB audit

## Phase E — Responsive / performance
- [DONE] Public smoke + CDP overflow @ 360 (home/compare = 0)
- [DONE] Detail view location amenities prefetch
- [PARTIAL] Full CRM viewport/screenshot sweep 360–1920
- [PENDING] Broader N+1 / image audit

## Phase F — Full tests + report
- [DONE] Full `manage.py test` → **286 OK**
- [DONE] `manage.py check` → 0 issues
- [DONE] `LOCAL_READINESS_REPORT.md` updated with final counts
