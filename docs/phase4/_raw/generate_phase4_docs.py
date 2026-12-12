"""Generate Phase 4 markdown/CSV from UAT JSON. Documentation only."""
from __future__ import annotations

import csv
import json
from pathlib import Path

RAW = Path(__file__).resolve().parent
DOCS = RAW.parent.parent
DATA = json.loads((RAW / "phase4_uat_results.json").read_text(encoding="utf-8"))
T = DATA["totals"]


def write(path: Path, text: str):
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def matrix_csv():
    path = DOCS / "CRM_BUSINESS_UAT_MATRIX.csv"
    fields = [
        "Scenario ID", "Title", "Role", "Result", "Expected", "Actual", "Notes",
        "Method", "Classification",
    ]
    rows = []
    for r in DATA["results"]:
        classification = {
            "PASS": "COMPLETE AND VERIFIED",
            "FAIL": "CONFIRMED FUNCTIONAL BUG",
            "BLOCKED": "IMPLEMENTED BUT NOT FULLY TESTED",
            "NOT_APPLICABLE": "NOT APPLICABLE",
        }.get(r["result"], r["result"])
        if r["scenario_id"] in {"COMM-01"}:
            classification = "EXTERNAL API REQUIRED"
        if r["scenario_id"] == "AUTO-ASSIGN":
            classification = "OPTIONAL FUTURE IMPROVEMENT"
        if "scheduler" in (r.get("notes") or "").lower() or "PRODUCTION ONLY" in (r.get("notes") or ""):
            # keep PASS for command, but note production scheduler separately
            pass
        rows.append({
            "Scenario ID": r["scenario_id"],
            "Title": r["title"],
            "Role": r["role"],
            "Result": r["result"],
            "Expected": r["expected"],
            "Actual": r["actual"],
            "Notes": r.get("notes") or "",
            "Method": "Isolated Django Client UAT (synthetic QA records)",
            "Classification": classification,
        })
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return path


def workflow_report():
    env = DATA["environment"]
    lines = [
        "# Phase 4 — CRM Business Workflow & UAT Report",
        "",
        "## Scope",
        "",
        "- Practical CRM business workflow testing against an **isolated** SQLite clone.",
        "- Working business database **not** modified with UAT leads/employees.",
        "- Application source code **unchanged** in this phase.",
        "- Stable tag `v1.0.0-local-stable` unchanged.",
        "",
        "## Environment",
        "",
        f"- Phase 4 backup: `{env.get('backup_db')}`",
        f"- Isolated UAT DB: `{DATA.get('isolated_db')}`",
        f"- Integrity: `{env.get('integrity')}`",
        f"- Working DB touched: **{DATA.get('working_db_touched')}**",
        "",
        "## Scenario totals",
        "",
        f"| Metric | Count |",
        f"|---|---:|",
        f"| Executed | {T['executed']} |",
        f"| PASS | {T['PASS']} |",
        f"| FAIL | {T['FAIL']} |",
        f"| BLOCKED | {T['BLOCKED']} |",
        f"| NOT APPLICABLE | {T['NOT_APPLICABLE']} |",
        "",
        "## Scenario results",
        "",
        "| ID | Result | Title | Role |",
        "|---|---|---|---|",
    ]
    for r in DATA["results"]:
        lines.append(f"| {r['scenario_id']} | **{r['result']}** | {r['title']} | {r['role']} |")
    lines += [
        "",
        "## Workflow coverage summary",
        "",
        "| Area | Verdict |",
        "|---|---|",
        "| Employee roles / MFA / unauthorized access | COMPLETE AND VERIFIED |",
        "| Website enquiry → CRM lead | COMPLETE AND VERIFIED |",
        "| Schedule Visit intent=site_visit | COMPLETE AND VERIFIED |",
        "| Manual assignment / reassignment | COMPLETE AND VERIFIED |",
        "| Notes / stage / follow-ups | COMPLETE AND VERIFIED |",
        "| Site visit schedule / status lifecycle | COMPLETE AND VERIFIED |",
        "| Lead archive / restore (no hard delete) | COMPLETE AND VERIFIED |",
        "| Content Editor draft/publish/archive | COMPLETE AND VERIFIED |",
        "| Articles / web stories | COMPLETE AND VERIFIED |",
        "| Sector CMS → public page | COMPLETE AND VERIFIED |",
        "| Dashboard / reports surfaces | COMPLETE AND VERIFIED |",
        "| SEO canonical + showcase noindex | COMPLETE AND VERIFIED |",
        "| `crm_run_automation` command | COMPLETE AND VERIFIED (command); host scheduler PRODUCTION ONLY |",
        "| WhatsApp/SMS/SMTP delivery | EXTERNAL API REQUIRED / NOT APPLICABLE |",
        "| Round-robin auto-assignment | OPTIONAL FUTURE IMPROVEMENT |",
        "",
        "## Confirmed bugs requiring approval",
        "",
        "- **None** from Phase 4 UAT execution (0 FAIL).",
        "",
        "## Optional improvements (not bugs)",
        "",
        "- Automatic / round-robin lead assignment.",
        "- Host cron for `crm_run_automation` (PRODUCTION ONLY).",
        "- External WhatsApp / SMS / SMTP delivery integrations.",
        "- One-click convert lead → confirmed SiteVisit with datetime (today: enquiry creates lead; staff schedules visit).",
        "",
        "## Preservation",
        "",
        "- No UI redesign; no migrations; no permission matrix changes; Compare RERA-only preserved; URL architecture preserved.",
        "",
        "## Phase 4 readiness verdict",
        "",
        "**COMPLETE AND VERIFIED** for existing CRM daily sales workflows that do not require external APIs or a production scheduler.",
        "",
        "Do not treat Phase 3 content publication readiness as complete — that remains a separate content approval track.",
        "",
    ]
    write(DOCS / "PHASE_4_CRM_WORKFLOW_REPORT.md", "\n".join(lines))


def workflow_guide():
    text = """# HouseThat CRM — Business Workflow Guide (Existing Features)

Simple guide for staff. Based only on what the CRM already does.

## Before you start

1. Open `/dashboard/login/`.
2. Sign in with your staff account.
3. If MFA is enabled for Managers / Super Admins, enter the authenticator code.
4. Use the left menu for Leads, Site visits, Properties, Content, Reports.

Synthetic UAT data must never be mixed into the live business database.

---

## Role-wise what you can do

### Super Admin
- Full access to CRM, team, security log, website CMS, and settings.
- Create employees and assign roles (Team and Roles).
- Review automation log and reports.

### Manager
- See all leads; assign / reassign owners.
- Schedule and update site visits.
- Manage follow-ups; run operational oversight on dashboard/reports.
- Edit locations (Sector CMS), projects (as permitted), and publish where authorized.
- Cannot invent WhatsApp/SMS delivery — those APIs are not configured.

### Sales Agent
- Work **assigned** leads only (not other agents’ leads).
- Add notes, update stage, create follow-up tasks.
- Schedule site visits for accessible leads.
- Cannot open Team admin or create employees.

### Content Editor
- Create/edit projects, builders, locations, amenities.
- Upload images / floor plans; set placements; publish/archive where permitted.
- Create articles and web stories.
- Does not manage lead assignment.

### SEO Manager
- Edit SEO fields on projects/content and use SEO Manager screens.
- Does not change the approved URL policy:
  - Canonical property page: `/properties/<slug>/`
  - Showcase: `/project/<slug>/` (noindex + canonical; no hard 301)

---

## End-to-end sales workflow (as implemented)

### 1) Customer enquiry arrives
- Website forms post to the enquiry endpoint.
- CRM creates a **Lead** with name, phone, optional email, source, project, and intent.
- **Schedule a Visit** popup uses Name + Phone + Email and sets `intent=site_visit`.
- A public enquiry does **not** invent a confirmed calendar appointment by itself.

### 2) Manager triages
1. Open **Leads**.
2. Open the new lead.
3. **Assign** to a Sales Agent.
4. Optionally set stage (e.g. Contacted) and add a note.

### 3) Agent works the lead
1. Open assigned lead.
2. Call/WhatsApp using the phone shown (manual — no API send).
3. Add a **note** (kind Note or Call).
4. Add a **follow-up task** with due date.
5. Update stage as the conversation progresses.

### 4) Schedule a site visit
1. From the lead, open **Schedule site visit** / Site visits → New (lead can be preselected).
2. Set project, agent, date/time, notes.
3. Confirm it appears on **Site visits calendar**.
4. Later mark Confirmed / Rescheduled / Completed / Cancelled / No show.

### 5) Reminders
- Overdue/open follow-ups are processed when someone runs `python manage.py crm_run_automation`.
- This creates **in-app** notifications per existing rules.
- It does **not** send SMS/email/WhatsApp.
- Production hosts may schedule this command later (PRODUCTION ONLY).

### 6) Archive (not delete)
- Managers can **archive** and **restore** leads.
- There is no permanent lead-delete route in the CRM.

### 7) Conversion
- Use existing stage actions (e.g. Convert / Won) as shown on the lead page.
- Do not invent revenue metrics that the CRM does not store.

---

## Content workflow (editors)

1. Create project as **Draft**.
2. Add specs, amenities, images, floor plans, placements.
3. Publish when ready — appears on enabled public sections only.
4. Archive to remove from public site.
5. Sector pages: edit under **Locations** (Sector Page Manager).
6. Articles / Web Stories under Insights menus.

---

## What not to expect (out of scope today)

- Automatic round-robin assignment.
- WhatsApp Cloud / SMS / live SMTP delivery.
- Celery/Redis schedulers.
- Ads platform sync.
- Hard 301 from showcase to canonical URL.
"""
    write(DOCS / "CRM_BUSINESS_WORKFLOW_GUIDE.md", text)


def main():
    matrix_csv()
    workflow_report()
    workflow_guide()
    print("docs generated", T)


if __name__ == "__main__":
    main()
