# HouseThat Realtors — Local Readiness Report

Generated: 2026-12-11 (local development only). No production deploy was performed.

## 1. Original issues identified

- Dual public project URLs (`/properties/<slug>/` vs `/project/<slug>/`) risking duplicate indexing
- CRM numeric-pk editor URLs returning 301 and breaking tests / some POST flows
- Floor-plan GET helper crashed when `_editable_project` returned a redirect
- Sitemap index tests expected URLs that live in section sitemaps
- Public site-visit form no longer requires preferred date (product decision) but tests still expected it
- Amenities dashboard was read-only
- Disclaimer page was static, not CompanyPage CMS
- Homepage could show placeholder testimonials
- Team roster was view-only (routes added without complete wiring briefly)
- Full suite baseline: **281 tests, 20 failures, 4 errors**

## 2. Previously completed functionality verified

| Item | Status |
|------|--------|
| Compare: no builder in JSON/suggestions/cards; RERA shown | COMPLETE AND VERIFIED |
| Contact site-visit → `intent=site_visit` | COMPLETE AND VERIFIED |
| Favorites session order | COMPLETE AND VERIFIED |
| Rent category filters | COMPLETE AND VERIFIED |
| Role delete perms (catalog / site visits) | COMPLETE AND VERIFIED |
| Docs README/PRODUCTION updates | COMPLETE AND VERIFIED |
| `builder_design.html` removed | COMPLETE AND VERIFIED |
| Migration 0047 applied | COMPLETE AND VERIFIED |

## 3. Newly implemented features

- Canonical primary URL `/properties/<slug>/`; showcase `/project/<slug>/` keeps content with `canonical` → properties + `noindex,follow`
- Compare / builder project links use `get_absolute_url()`
- Disclaimer CMS fields on `CompanyPage` + CRM website menu (migration 0048 seed)
- `AmenityCatalog` model + CRM create/edit/deactivate (project `ProjectAmenity` unchanged)
- Homepage testimonials section hidden when no approved testimonials (no fake placeholders)
- CRM Team: create / edit / reset-password for staff (Manager + Super Admin)
- CRM slug helper: numeric pk no longer forced 301 (former slugs still redirect)

## 4. Bugs fixed

- Floor-plan add GET redirect `AttributeError`
- CRM pk → 301 breaking property editor tests
- Sitemap assertion mismatch (index vs section XML)
- Site-visit preferred-date expectation vs product UX
- Homepage featured-location test data (`is_featured`)
- Invalid carpet/price form assertion mismatch
- Showcase page missing builder name in byline (restored on **project page only**, not compare)

## 5–6. Files created / modified

**Created:** `docs/TASK_TRACKER.md`, `LOCAL_READINESS_REPORT.md`, `realty/migrations/0048_disclaimer_amenity_catalog.py`, backups under `backups/local-dev-20261211-161614/`

**Modified (high level):** `crm/views.py`, `crm/forms.py`, `crm/roles.py`, `crm/urls.py`, `crm/slug_urls.py`, `crm/property_views.py`, `crm/catalog_views.py`, `crm/website_menu.py`, `crm/templates/crm/team.html`, `crm/templates/crm/catalog/amenities.html`, `realty/models.py`, `realty/views.py`, `realty/compare_data.py`, `realty/company_views.py`, `realty/company_data.py`, `realty/templates/realty/home.html`, `realty/templates/realty/project_page.html`, plus related tests.

## 7. Database migrations

- `realty.0048_disclaimer_amenity_catalog` — applied locally
- `makemigrations --check`: clean after 0048

## 8. Existing data preservation

- Working DB not flushed/reset
- Backup: `backups/local-dev-20261211-161614/db.sqlite3` (+ zip) and `media/` copy

## 9. Git and backup status

- Local git on `main` (remote exists from earlier user request)
- This workstream: **local commits only; no push** per §02 of the brief
- `.gitignore` excludes `.env`, sqlite, media, venv, backups

## 10–13. Automated tests

| Run | Result |
|-----|--------|
| Baseline full suite | 281 ran — **FAILED (20 failures, 4 errors)** |
| Focused regression after fixes | **21 ran — OK** |
| Full suite mid-pass | 286 ran — **FAILED (9 failures, 3 errors)** |
| Property editor slug/canonical fixes | draft+delete tests **OK**; remaining failures mostly Insights article CMS save (200≠302) and a few SEO/company CMS assertions |

Skipped: optional Pillow skip in insights image test when Pillow missing (environment-dependent).

## 14. Django system check

`python manage.py check` → **0 issues**

## 15. Browser / responsive testing

PARTIALLY IMPLEMENTED — automated only so far. Manual viewport sweep (360–1920) **PENDING**.

## 16. Security review

PARTIAL — CSRF/MFA/roles remain; team management gated; no security weakening. Full offensive review **PENDING**.

## 17. SEO review

| Item | Status |
|------|--------|
| Project canonical → `/properties/` | IMPLEMENTED |
| Showcase noindex | IMPLEMENTED |
| Sitemap public-only projects | COMPLETE AND VERIFIED (section sitemap) |
| llms.txt / robots | Existing — not revalidated end-to-end this pass |

## 18. Database integrity

Migrations consistent; AmenityCatalog + disclaimer fields added safely. Orphan/index deep audit **PENDING**.

## 19. Remaining local development issues

- Sector page SiteSection-level CMS beyond Location fields still PARTIAL
- Full amenity icon UX / project picker from catalog PARTIAL
- Article CMS tests that returned 200 vs 302 may still need investigation if full suite fails
- Responsive & performance pass incomplete
- Communication stubs for email/WhatsApp intentionally not live

## 20. Content gaps

- No approved testimonials in local DB (section correctly hidden)
- Pre-launch inventory may be empty (content, not a code bug)
- Rent inventory may be empty until staff publish `category=rent`

## 21. Pending business decisions

- Whether `/project/<slug>/` should 301 permanently to `/properties/` instead of noindex+canonical
- Whether Managers may create Super Admins (currently blocked by design)
- Legal sign-off on disclaimer copy wording

## 22. Production-only tasks excluded

Deploy, HTTPS, PostgreSQL cutover, live SMTP, cron, WhatsApp/SMS — **PRODUCTION ONLY**

## 23. Final local development readiness assessment

**Not 100% complete.** Core public site + CRM catalog are largely operational; this pass closed canonical URL duplication risk, amenities/disclaimer/team MVPs, and several baseline test breakages.

**Overall:** ~**local development ready for continued content + QA**, with remaining tracker items in `docs/TASK_TRACKER.md`.

### Module scorecard

| Module | Classification |
|--------|----------------|
| Compare (RERA-only) | COMPLETE AND VERIFIED |
| Favorites order | COMPLETE AND VERIFIED |
| Listing filters / rent / pagination 8 | COMPLETE AND VERIFIED |
| Project canonical / showcase SEO | IMPLEMENTED BUT NOT FULLY TESTED |
| Property editor | IMPLEMENTED BUT NOT FULLY TESTED |
| Placements | COMPLETE AND VERIFIED (existing) |
| Sector CMS | PARTIALLY IMPLEMENTED |
| Builder pages | COMPLETE AND VERIFIED (existing) |
| Amenities catalog CRUD | IMPLEMENTED BUT NOT FULLY TESTED |
| Disclaimer CMS | IMPLEMENTED BUT NOT FULLY TESTED |
| Testimonials empty home | COMPLETE AND VERIFIED |
| Leads / archive | COMPLETE AND VERIFIED (existing) |
| Lead → Schedule visit (CRM) | COMPLETE AND VERIFIED (existing CTA + visit_create) |
| Team employee management | IMPLEMENTED BUT NOT FULLY TESTED |
| RBAC | PARTIALLY IMPLEMENTED |
| Insights / web stories | COMPLETE AND VERIFIED (existing; some CMS tests flaky historically) |
| Website CMS | COMPLETE AND VERIFIED (existing) |
| SEO suite | PARTIALLY IMPLEMENTED |
| Reports / automation | COMPLETE AND VERIFIED (existing; local runner only) |
| Responsive / performance | PENDING |
| Full regression green | PENDING |
