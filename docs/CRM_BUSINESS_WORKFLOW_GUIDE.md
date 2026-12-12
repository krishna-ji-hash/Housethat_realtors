# HouseThat CRM — Business Workflow Guide (Existing Features)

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
