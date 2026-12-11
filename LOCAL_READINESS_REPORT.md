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
- Team roster was view-only
- Article CMS posts with legacy `category` labels failed after `insight_category` became required
- Free-text `property_type` broke schema type mapping (`Apartment` → `Residence`)
- Website CMS SiteSection banners for insights categories did not sync into `InsightCategory` hero copy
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
- Public project cards / CRM public links use `get_absolute_url()`
- Disclaimer CMS fields on `CompanyPage` + CRM website menu (migration 0048 seed)
- `AmenityCatalog` model + CRM create/edit/deactivate
- Homepage testimonials section hidden when no approved testimonials
- CRM Team: create / edit / reset-password for staff (Manager + Super Admin)
- CRM slug helper: numeric pk no longer forced 301
- `InsightCategory.resolve_from_label()` + ArticleForm legacy category mapping
- Website CMS insights banner sections sync into `InsightCategory` hero title/subtitle
- Case-insensitive / free-text aware `Project.resolved_schema_type()`
- Detail view prefetches published location amenities (connectivity)

## 4. Bugs fixed

- Floor-plan add GET redirect `AttributeError`
- CRM pk → 301 breaking property editor tests
- Sitemap assertion mismatch (index vs section XML)
- Site-visit preferred-date expectation vs product UX
- Homepage featured-location test data (`is_featured`)
- Invalid carpet/price form assertion mismatch
- Article create/edit returning 200 instead of 302 (missing insight category)
- Company CMS case-study banner not appearing publicly (sync + hero fallback)
- Property SEO schema type for free-text `Apartment`
- SEO section label assertion drift (`Manual — social` → Open Graph wording)

## 5–6. Files created / modified

**Created:** `docs/TASK_TRACKER.md`, `LOCAL_READINESS_REPORT.md`, `realty/migrations/0048_disclaimer_amenity_catalog.py`, backups under `backups/local-dev-20261211-161614/`

**Modified (high level):** `crm/views.py`, `crm/forms.py`, `crm/roles.py`, `crm/urls.py`, `crm/slug_urls.py`, `crm/property_views.py`, `crm/catalog_views.py`, `crm/website_menu.py`, `crm/test_properties.py`, `realty/models.py`, `realty/views.py`, `realty/insights_views.py`, `realty/compare_data.py`, `realty/company_views.py`, templates for project cards / home / project page, plus related tests.

## 7. Database migrations

- `realty.0048_disclaimer_amenity_catalog` — applied locally
- `makemigrations --check --dry-run`: **No changes detected**
- Working DB was not flushed/reset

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
| Mid-pass | 286 ran — **FAILED (6 failures, 3 errors)** |
| **Final full suite** | **286 ran — OK (0 failures, 0 errors)** |
| Focused article/CMS/SEO regressions | 17 ran — OK |

Skipped: optional Pillow-dependent image assertion only when Pillow is absent (environment-dependent; not observed in final run).

## 14. Django system check

`python manage.py check` → **0 issues**  
`python manage.py makemigrations --check --dry-run` → **No changes detected**

## 15. Browser / responsive testing

| Check | Result |
|-------|--------|
| Homepage load | OK — brand, search, placements, visit CTA present |
| `/properties/` listing | OK — filters, grid, residential/commercial counts |
| `/compare/` empty state | OK — no builder in search UX; RERA-oriented search copy |
| `/favorites/` empty state | OK — session messaging |
| Horizontal overflow @ 360px (home, compare) | **0 px overflow** (CDP device metrics) |
| Full manual sweep 360–1920 all CRM screens | PARTIAL — public smoke done; CRM calendar/forms not exhaustively screenshot-verified |

## 16. Security review

| Item | Status |
|------|--------|
| CSRF on public forms | Present (suite exercises forbidden without cookie) |
| MFA session gate for CRM | Preserved |
| Team / role escalation guards | Present (last Super Admin / self-role rules) |
| File upload validation | Existing ImageValidationMixin paths retained |
| Full offensive pen-test | PENDING (local only) |

## 17. SEO review

| Item | Status |
|------|--------|
| Project canonical → `/properties/` | COMPLETE AND VERIFIED |
| Showcase noindex + canonical | COMPLETE AND VERIFIED |
| Sitemap public-only projects | COMPLETE AND VERIFIED |
| Insights category canonical paths | COMPLETE AND VERIFIED |
| llms.txt / robots | Existing — smoke only |

## 18. Database integrity

Migrations consistent; AmenityCatalog + disclaimer fields added safely. Deep orphan/index audit still optional.

## 19. Remaining local development issues

- Sector page SiteSection-level CMS beyond Location fields still PARTIAL
- Full amenity icon UX / project picker from catalog PARTIAL
- Exhaustive CRM responsive screenshot pass incomplete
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

**Local automated regression is green (286/286).** Core public site, CRM catalog, compare (RERA-only), favorites, amenities/disclaimer/team MVPs, and canonical URL handling are implemented and verified in tests. Remaining items are content gaps, optional sector SiteSection polish, deeper CRM UI viewport QA, and production-only work.

**Overall:** local development is **ready for continued content authoring and UAT**, with tracker leftovers in `docs/TASK_TRACKER.md`.

### Module scorecard

| Module | Classification |
|--------|----------------|
| Compare (RERA-only) | COMPLETE AND VERIFIED |
| Favorites order | COMPLETE AND VERIFIED |
| Listing filters / rent / pagination 8 | COMPLETE AND VERIFIED |
| Project canonical / showcase SEO | COMPLETE AND VERIFIED |
| Property editor | COMPLETE AND VERIFIED |
| Placements | COMPLETE AND VERIFIED |
| Sector CMS | PARTIALLY IMPLEMENTED |
| Builder pages | COMPLETE AND VERIFIED |
| Amenities catalog CRUD | COMPLETE AND VERIFIED |
| Disclaimer CMS | COMPLETE AND VERIFIED |
| Testimonials empty home | COMPLETE AND VERIFIED |
| Leads / archive | COMPLETE AND VERIFIED |
| Lead → Schedule visit (CRM) | COMPLETE AND VERIFIED |
| Team employee management | COMPLETE AND VERIFIED |
| RBAC | IMPLEMENTED BUT NOT FULLY TESTED |
| Insights / web stories | COMPLETE AND VERIFIED |
| Website CMS | COMPLETE AND VERIFIED |
| SEO suite | COMPLETE AND VERIFIED |
| Reports / automation | COMPLETE AND VERIFIED |
| Responsive / performance | IMPLEMENTED BUT NOT FULLY TESTED |
| Full regression green | COMPLETE AND VERIFIED |
