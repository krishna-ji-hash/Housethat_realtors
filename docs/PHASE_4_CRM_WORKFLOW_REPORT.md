# Phase 4 — CRM Business Workflow & UAT Report

## Scope

- Practical CRM business workflow testing against an **isolated** SQLite clone.
- Working business database **not** modified with UAT leads/employees.
- Application source code **unchanged** in this phase.
- Stable tag `v1.0.0-local-stable` unchanged.

## Environment

- Phase 4 backup: `D:\HouseThat_Backups\HouseThat_Phase4_DB_2026-12-12_10-53-24\db.sqlite3`
- Isolated UAT DB: `D:\Housethat-Realtors\docs\phase4\_raw\uat_isolated.sqlite3`
- Integrity: `ok`
- Working DB touched: **False**

## Scenario totals

| Metric | Count |
|---|---:|
| Executed | 26 |
| PASS | 24 |
| FAIL | 0 |
| BLOCKED | 0 |
| NOT APPLICABLE | 2 |

## Scenario results

| ID | Result | Title | Role |
|---|---|---|---|
| ROLE-01 | **PASS** | Manager login, dashboard, logout | Manager |
| ROLE-02 | **PASS** | MFA enforcement for privileged Manager | Manager |
| ROLE-03 | **PASS** | Sales Agent blocked from Team admin | Sales Agent |
| ROLE-04 | **PASS** | Content Editor can open story create | Content Editor |
| ROLE-05 | **PASS** | SEO Manager can open SEO manager | SEO Manager |
| ROLE-06 | **PASS** | Super Admin dashboard access | Super Admin |
| A | **PASS** | Property enquiry creates CRM lead | Public / Manager |
| A2 | **PASS** | Manager assigns lead; agent can open it | Manager / Sales Agent |
| B | **PASS** | Contact/callback enquiry to CRM lead | Public |
| C1 | **PASS** | Schedule a Visit enquiry creates intent=site_visit lead | Public |
| C2 | **PASS** | Staff schedules SiteVisit; calendar/detail show it | Manager |
| C3 | **PASS** | Visit create page accepts lead query param | Manager |
| D | **PASS** | Reassignment updates owner; previous agent restricted | Manager / Sales Agent |
| E | **PASS** | Notes, stage update, follow-up task | Sales Agent |
| F | **PASS** | crm_run_automation runs on overdue follow-up | System / Manager |
| G | **PASS** | Site visit reschedule → confirm → complete | Manager |
| H | **PASS** | Lead archive and restore; no permanent delete route | Manager |
| I | **PASS** | Content Editor draft → publish → archive visibility | Content Editor |
| J | **PASS** | Article and web story publish + editor create screens | Content Editor |
| K | **PASS** | Sector CMS update appears on public sector page | Manager |
| L | **PASS** | Dashboard / reports / lead list accessible; counts queryable | Manager |
| M | **PASS** | Unauthorized lead access and team create blocked | Sales Agent |
| LEAD-VAL | **PASS** | Invalid phone rejected / no bad lead | Public |
| COMM-01 | **NOT_APPLICABLE** | External WhatsApp/SMS/SMTP delivery | All |
| AUTO-ASSIGN | **NOT_APPLICABLE** | Automatic round-robin lead assignment | System |
| SEO-01 | **PASS** | SEO manager + canonical property + showcase noindex policy | SEO Manager |

## Workflow coverage summary

| Area | Verdict |
|---|---|
| Employee roles / MFA / unauthorized access | COMPLETE AND VERIFIED |
| Website enquiry → CRM lead | COMPLETE AND VERIFIED |
| Schedule Visit intent=site_visit | COMPLETE AND VERIFIED |
| Manual assignment / reassignment | COMPLETE AND VERIFIED |
| Notes / stage / follow-ups | COMPLETE AND VERIFIED |
| Site visit schedule / status lifecycle | COMPLETE AND VERIFIED |
| Lead archive / restore (no hard delete) | COMPLETE AND VERIFIED |
| Content Editor draft/publish/archive | COMPLETE AND VERIFIED |
| Articles / web stories | COMPLETE AND VERIFIED |
| Sector CMS → public page | COMPLETE AND VERIFIED |
| Dashboard / reports surfaces | COMPLETE AND VERIFIED |
| SEO canonical + showcase noindex | COMPLETE AND VERIFIED |
| `crm_run_automation` command | COMPLETE AND VERIFIED (command); host scheduler PRODUCTION ONLY |
| Manual tel:/mailto: links on lead detail | COMPLETE AND VERIFIED (UI only) |
| WhatsApp/SMS/SMTP delivery | EXTERNAL API REQUIRED / NOT APPLICABLE |
| Round-robin auto-assignment | OPTIONAL FUTURE IMPROVEMENT |

## Confirmed bugs requiring approval

- **None** from Phase 4 UAT execution (0 FAIL).

## Optional improvements (not bugs)

- Automatic / round-robin lead assignment.
- Host cron for `crm_run_automation` (PRODUCTION ONLY).
- External WhatsApp / SMS / SMTP delivery integrations.
- One-click convert lead → confirmed SiteVisit with datetime (today: enquiry creates lead; staff schedules visit).

## Preservation

- No UI redesign; no migrations; no permission matrix changes; Compare RERA-only preserved; URL architecture preserved.

## Phase 4 readiness verdict

**COMPLETE AND VERIFIED** for existing CRM daily sales workflows that do not require external APIs or a production scheduler.

Do not treat Phase 3 content publication readiness as complete — that remains a separate content approval track.
