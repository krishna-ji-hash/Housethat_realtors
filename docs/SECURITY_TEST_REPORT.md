# Local Security Test Report — HouseThat Realtors

**Date:** 2026-12-11  
**Target:** Local Django app only (`127.0.0.1` / isolated test database)  
**Constraint:** No MFA bypass, no production/external testing, no auth weakening.

## Summary

Role gates, CSRF, MFA enforcement (when `CRM_REQUIRE_MFA=True`), IDOR on leads, open-redirect hardening on login `next`, XSS escaping on lead list, and archive-not-delete behaviour were verified via automated tests in `crm/test_final_acceptance.py` plus the existing CRM/realty suite. **No critical local vulnerabilities confirmed in this pass.** Minor CSS overflow issues were UX bugs, not security issues.

## Roles exercised

| Role | Auth surface | Result |
|------|--------------|--------|
| Super Admin | Existing suite + staff gates | PASS |
| Manager | Smoke URLs, lead assign/archive, MFA tests | PASS |
| Sales Agent | Blocked team/audit; cannot view/archive foreign leads | PASS |
| Content Editor | `story_create` allowed; project editor | PASS |
| SEO | Existing SEO permission tests retained | PASS |
| Anonymous | CRM redirects to `/dashboard/login/` | PASS |

## Control results

| Control | Method | Result |
|---------|--------|--------|
| Authentication required | GET CRM smoke URLs unauthenticated | Redirect to login |
| MFA enforcement | `@override_settings(CRM_REQUIRE_MFA=True)` without session flag | Redirect to `mfa_verify` |
| MFA TOTP login | Login → TOTP → dashboard | PASS |
| RBAC — Sales Agent admin surfaces | GET team / team_create / audit_log | **403** |
| RBAC — Sales Agent team POST | POST team_create | **403**; user not created |
| IDOR — lead detail | Agent opens other agent’s lead | **403/404** |
| IDOR — lead archive | Agent archives foreign lead | Denied; `archived_at` unchanged |
| CSRF | Client with `enforce_csrf_checks` POSTs lead note | **403** |
| Open redirect | Login `next=https://evil.example/` | Location never contains evil host |
| XSS reflection | Lead name `<script>…` in list | Escaped / not executable HTML |
| Unsafe HTML upload as project image | POST attempt / assert no `.html` ProjectImage | PASS (no html asset stored) |
| Privilege — story create | Manager **403**; Content Editor **200** | Documents intentional add_article split |
| Unauthorized hard delete leads | `crm:lead_delete` | **NoReverseMatch** (archive/restore only) |
| Duplicate / accidental delete | Lead archive toggles archive; record remains | PASS |
| Session MFA flag | Privileged dashboard requires `crm_mfa_verified` when MFA on | PASS |
| Password reset staff-only | Existing `crm.tests` | Retained PASS in full suite |
| Sensitive lead data | Agent scoped to assigned leads | PASS |

## SQL injection / XSS / upload

Django ORM parameterization used throughout CRM queries under test. Template auto-escaping confirmed on lead list XSS case. File fields continue to use existing validation mixins; HTML-named project images rejected / not stored in acceptance check. Broader fuzzing of upload MIME edge cases remains optional ops hardening (not a confirmed local vuln in this pass).

## Sensitive data exposure

- CRM pages serve `noindex,nofollow` meta on staff UI (observed in lead detail HTML during E2E).  
- Public site does not expose CRM lead PII via tested public routes.  
- Working database was not dumped into docs; backups stay under gitignored `backups/`.

## Regression coverage added

`crm/test_final_acceptance.py`:

- `FinalSecurityMatrixTests` (10 cases)  
- Role smoke + story_create permission split  
- E2E enquiry → assign → visit (authorization-aware manager session)

Full suite after changes: **306 OK**.

## Confirmed vulnerabilities fixed this pass

None classified as security vulnerabilities. Responsive overflow on SEO/Location forms fixed in CSS (see `docs/FINAL_QA_REPORT.md`).

## Residual / production-only

| Item | Status |
|------|--------|
| Live pen-test / external scanners | PRODUCTION ONLY |
| Force `CRM_REQUIRE_MFA=True` in production | PRODUCTION config |
| HTTPS / secure cookies / HSTS | PRODUCTION ONLY |
| WAF / rate limits at edge | PRODUCTION ONLY |
| Offensive exploit development | Out of scope (local authorized verification only) |

## Ephemeral QA account

`qa-viewport` Manager used only for authenticated browser sweep; deactivated and password made unusable after testing.
