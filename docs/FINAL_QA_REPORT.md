# Final Local QA Report — HouseThat Realtors

**Date:** 2026-12-11  
**Baseline commit:** `bd053ec`  
**Verification commit:** (see git log after QA commit)  
**Migration head:** `realty.0049_location_sector_cms`  
**Scope:** Local acceptance only — no production deploy, no remote push, no live SMTP/WhatsApp.

## Verdict

Local acceptance testing completed. Confirmed CRM mobile overflow bugs on SEO Manager and Location Sector CMS were fixed. Automated suite: **306 passed / 0 failed / 0 skipped**. Authenticated CRM viewport matrix: **138 / 138 OK** across six widths with **0 console errors**.

## Preserve checks (approved behaviour)

| Rule | Result |
|------|--------|
| Compare RERA-only; no builder in UI/JSON | PASS (`crm.test_final_acceptance` + prior compare tests) |
| Sector CMS via Location | PASS (CRM Location editor + public sector page) |
| Canonical `/properties/<slug>/` | PASS (documented + suite) |
| Showcase `/project/<slug>/` noindex + canonical; **no hard 301** | PASS (`docs/PROJECT_URLS.md` unchanged policy) |
| Existing DB / media / config preserved | PASS (no flush; additive QA only; ephemeral `qa-viewport` deactivated) |

## Automated regression

| Command | Result |
|---------|--------|
| `python manage.py check` | 0 issues |
| `python manage.py makemigrations --check --dry-run` | No changes detected |
| `python manage.py showmigrations realty` | Through **0049** applied |
| `python manage.py test` | **306** ran — **OK** (was 288; +18 final acceptance) |

New module: `crm/test_final_acceptance.py` (security matrix, CRM smoke, E2E workflow, compare presence).

## Authenticated CRM responsive testing

**Method:** Playwright Chromium against `http://127.0.0.1:8000` using ephemeral Manager `qa-viewport` (password rotated/unusable after run; account deactivated). MFA remained enabled as configured (`CRM_REQUIRE_MFA=False` locally — not bypassed).

**Viewports:** 360, 390, 768, 1024, 1440, 1920  
**Modules covered:** Dashboard, Projects + create/editor, Leads + detail, Site visits + calendar + create, Builders, Locations + Sector CMS, Amenities, Team, Articles, Web Stories nav, Testimonials, Website CMS, SEO, Reports, Automation, Account security, Notifications.

| Metric | Value |
|--------|-------|
| Checks | 138 |
| Passed | 138 |
| Failed (after fix) | 0 |
| JS console errors | 0 |
| Unintended page overflow | 0 (post-fix) |
| Intentional `.d-table-wrap` scroll | Preserved |

**Evidence (local, gitignored):** `backups/crm-qa-20261211/`  
- `viewport_results.json`  
- `crm_http_smoke.json` (22 module routes HTTP 200)  
- Screenshots `{module}-{width}.png`  
- Runner: `run_crm_viewport_sweep.py`

### Bugs found and fixed

1. **SEO Manager @ 360/390** — page `scrollWidth` 612 from long `.d-help` list items inside `.d-row--tables` without wrap / min-width constraints.  
2. **Location Sector CMS @ 360** — file inputs / labels extended past viewport (~23px).  

**Fix:** `crm/static/crm/css/dashboard.css` — help-list wrap, file input max-width, row/photo/field mobile constraints; cache-bust `?v=20261211qa` in `crm/base.html`.

## End-to-end business workflows (isolated test DB)

Exercised in `FinalE2EWorkflowTests` (does not write fake inventory into the working SQLite):

1. Create project → amenities → publish + placements  
2. Public listing / home / detail visibility  
3. Favorites toggle + compare RERA (no builder)  
4. Public enquiry → CRM lead  
5. Assign agent  
6. Site visit + calendar + visit detail notes  
7. Follow-up task  
8. Archive → public 404; restore publish  
9. Article + web story publish  
10. Sector CMS field update → public sector page  
11. Sitemap + canonical on project detail  
12. Disclaimer page + testimonials empty-state hide  

## Module-by-module status

| Module | Status | Evidence |
|--------|--------|----------|
| Amenities CRUD + project assignment | VERIFIED | HTTP 200 + suite + editor |
| Employee create / edit / deactivate | VERIFIED | Team URLs 200; prior team tests |
| Employee role management | VERIFIED | RBAC suite + Manager vs Editor story_create |
| Disclaimer CMS | VERIFIED | E2E disclaimer 200 |
| Lead → SiteVisit | VERIFIED | E2E + CRM visit pages |
| Testimonials visibility | VERIFIED | Empty hide assertion |
| Homepage placements | VERIFIED | E2E featured home |
| CRM automation | VERIFIED | `/dashboard/automation/` 200 + automation tests |
| Reports | VERIFIED | `/dashboard/reports/` 200 |
| Media backup | VERIFIED | `backup_database --media` copies `MEDIA_ROOT` |
| DB backup / restore | VERIFIED | `backup_database` ran 20261211; prior isolated restore; suite `call_command("backup_database")` |
| Sector CMS (Location) | VERIFIED | Viewport + suite |
| Compare RERA-only | VERIFIED | Final acceptance |
| Showcase vs canonical URLs | VERIFIED | Docs + SEO tests |

Do **not** treat untested production hosting as verified.

## Remaining local blockers

None for approved local release baseline.

## Content gaps (not code bugs)

- Empty / sparse testimonials, rent inventory, pre-launch copy remain content operations.

## Production-only pending

HTTPS cutover, PostgreSQL migration, live SMTP, cron, WhatsApp/SMS APIs, hosting hardening, remote git push, full ops pen-test against production.

## Business decision (unchanged)

Hard 301 `/project/` → `/properties/` — **not implemented**; see `docs/PROJECT_URLS.md`.
