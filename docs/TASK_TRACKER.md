# HouseThat Local Development Task Tracker

Updated: 2026-12-11 (final local QA + Phase 2 release freeze). Status: DONE | IN_PROGRESS | PENDING | BLOCKED | BUSINESS_DECISION | PRODUCTION_ONLY

## Phase A — Backup, Git, baseline
- [DONE] Local git repo (`main`)
- [DONE] `.gitignore` excludes secrets/DB/media/venv
- [DONE] Backup `backups/` via `backup_database` (+ optional `--media`)
- [DONE] Isolated restore verification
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
- [DONE] Lead schedule visit CTA verified
- [DONE] ArticleForm resolves legacy category → InsightCategory
- [DONE] Website CMS insights banners sync to InsightCategory heroes
- [DONE] Sector SiteSection-equivalent CMS on Location — migration 0049

## Phase D — SEO / DB / Security
- [DONE] Canonical/noindex + schema type free-text fix
- [DONE] Sector SEO title/meta/canonical fields
- [DONE] Local security matrix + MFA/IDOR/CSRF/XSS/open-redirect tests (`crm/test_final_acceptance.py`)
- [DONE] `docs/SECURITY_TEST_REPORT.md`
- [PRODUCTION_ONLY] External / production pen-test
- [DONE] Isolated DB restore check + `backup_database`

## Phase E — Responsive / performance
- [DONE] Public HTTP 200 smoke for major routes
- [DONE] CDP overflow sampling @ 360 (public)
- [DONE] Authenticated CRM viewport sweep 360–1920 — **138/138 OK** (`backups/crm-qa-20261211/`)
- [DONE] SEO + Location mobile overflow CSS fixes
- [DONE] Sector page amenity/FAQ/gallery prefetch

## Phase F — Full tests + report
- [DONE] Full `manage.py test` → **306 OK** (was 288 at `bd053ec`)
- [DONE] `manage.py check` → 0 issues
- [DONE] `makemigrations --check` clean
- [DONE] `LOCAL_READINESS_REPORT.md` final QA update
- [DONE] `docs/FINAL_QA_REPORT.md`

## Phase 2 — Backup & stable release freeze
- [DONE] Timestamped backup `D:\HouseThat_Backups\HouseThat_Backup_2026-12-11_18-12-43`
- [DONE] Source ZIP + Git bundle + SQLite API DB backup + media ZIP + config meta
- [DONE] Archive / bundle / isolated DB+ORM verification + `MANIFEST.json`
- [DONE] Local tag `v1.0.0-local-stable` → `eaddf5e` (not pushed)
- [DONE] Freeze regression: 306 tests OK
- [DONE] `docs/BACKUP_AND_RESTORE.md`, `docs/LOCAL_RELEASE_FREEZE.md`
- [DONE] No application code changes in Phase 2

## Phase 3 — Content & inventory audit
- [DONE] Phase 3 DB backup `D:\HouseThat_Backups\HouseThat_Phase3_DB_2026-12-11_18-25-25`
- [DONE] Live inventory audit → `docs/content/*` + `docs/PHASE_3_CONTENT_READINESS.md`
- [DONE] Approval queue prepared; **no content/placement changes applied**
- [DONE] No application code changes; tag `v1.0.0-local-stable` unchanged
- [PENDING] Approved content updates (awaiting HouseThat review)

## Phase 4 — CRM business workflow UAT
- [DONE] Isolated UAT DB + Phase 4 backup (working DB untouched)
- [DONE] Role / MFA / enquiry / assign / follow-up / site visit / archive / content / SEO scenarios
- [DONE] `docs/PHASE_4_CRM_WORKFLOW_REPORT.md`, `CRM_BUSINESS_UAT_MATRIX.csv`, `CRM_BUSINESS_WORKFLOW_GUIDE.md`
- [DONE] 24 PASS / 0 FAIL / 2 NOT APPLICABLE (external API + auto-assign)
- [DONE] No application code changes; tag unchanged; no remote push
## Phase 5A — Local production readiness (no remote deploy)
- [DONE] Fresh DB backup + size/inventory baseline
- [DONE] Deploy templates: Gunicorn, Nginx, systemd, env examples, backup scripts
- [DONE] Expanded `.env.example` + `requirements-prod.txt`
- [DONE] Isolated collectstatic + `check --deploy` + secret failsafe evidence
- [DONE] Guides: deployment, Postgres migration, backup, rollback, server sizing, launch checklist
- [DONE] No app behaviour/UI changes; tag `v1.0.0-local-stable` unchanged; no push
## Phase 5B — Private staging (remote)
- [DONE] Local preflight: check / makemigrations / deploy artifacts / inventory
- [DONE] Fresh DB backup `HouseThat_Phase5B_DB_2026-12-12_11-15-44`
- [BLOCKED] Remote VPS inspection, SSH, Postgres, Gunicorn, Nginx, TLS, DNS
- [BLOCKED] Staging acceptance UAT — **HOSTING ACCESS REQUIRED**
- [DONE] Report: `docs/PHASE_5B_STAGING_DEPLOYMENT.md`
- [PENDING] Phase 5C production cutover — blocked on 5B + content gate
## Domain-independent deployment package
- [DONE] Neutral `example.com` placeholders in deploy/env templates
- [DONE] Packaging script `scripts/build_deployment_package.ps1`
- [DONE] Docs: DOMAIN_INDEPENDENT / FINAL_PACKAGE / NEW_DOMAIN / QUICK / MANIFEST
- [DONE] No actual domain attached; no remote deploy; tag preserved
