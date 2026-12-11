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
- [PARTIAL] Sector SiteSection-level CMS beyond Location fields
- [PARTIAL] Full amenity→project picker UX

## Phase D — SEO / DB / Security
- [PARTIAL] Canonical/noindex done; deeper SEO audit pending
- [PARTIAL] Security: team gates; full review pending
- [PENDING] Index/orphan DB audit

## Phase E — Responsive / performance
- [PENDING] Viewport sweep 360–1920
- [PENDING] N+1 / image / CRM list perf

## Phase F — Full tests + report
- [IN_PROGRESS] Full `manage.py test` after fixes
- [DONE] `LOCAL_READINESS_REPORT.md` (update with final counts when suite finishes)
