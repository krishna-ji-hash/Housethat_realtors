# HouseThat Realtors — Premium Django Website

A responsive navy / champagne-gold / ivory real estate website built with Django templates. Catalog, search, project pages, inquiries, site visits, favorites, comparison, insights and newsletter leads are managed from the staff CRM dashboard at `/dashboard/`.

## Run on Windows (Python 3.11+)

Open PowerShell in this folder (`d:\Housethat-Realtors`):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py makemigrations realty
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

If the `python` command is missing, use the Windows launcher instead: `py manage.py runserver`. If port 8000 is already in use, run `python manage.py runserver 127.0.0.1:8080`.

If PowerShell blocks the virtualenv script, run this once for your user account:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then open:

- Homepage: http://127.0.0.1:8000/
- CRM dashboard: http://127.0.0.1:8000/dashboard/
- Sitemap: http://127.0.0.1:8000/sitemap.xml
- Robots: http://127.0.0.1:8000/robots.txt

(`/admin/` redirects staff to the CRM login / dashboard.)

## Publish real content

Add records in the CRM in this order: **Locations → Builders → Projects → Articles**. Optional: amenities, approved testimonials, sourced price trends, and **Site settings** (phone, WhatsApp digits, map embed, hero image, metrics).

- Mark projects `featured` to pin them on the homepage.
- Set status to **New Launch** for the launches strip.
- Set `verified_at` and RERA only after documented verification.
- Approve testimonials before they appear publicly.
- Leads from callback, site-visit and WhatsApp-adjacent forms appear under **Leads**.
- Newsletter signups appear under **Newsletter subscribers**.

The homepage never invents property inventory, reviews or performance figures. Empty states are shown until you publish data.

The homepage hero uses a local brand image (`realty/img/hero-family-balcony.webp`) unless you upload a custom hero in Site settings. Replace it with licensed brand photography before launch.

## Local architecture notes

- **Canonical project URL:** `/properties/<slug>/`. The showcase at `/project/<slug>/` remains for backlinks with `canonical` + `noindex,follow` (optional hard 301 is a business decision). See `docs/PROJECT_URLS.md`.
- **Compare:** public compare UI shows RERA, not builder name. Builder remains on the Project model and other pages.
- **Sector pages:** edit each `/locations/<slug>/` under CRM **Locations** (hero, sections, gallery, FAQs, connectivity, SEO). Not a duplicate SiteSection system.
- **Placements:** `home_featured`, `home_launches`, `home_catalog`, `properties`, `builder`, `sector` — unpublished/archived projects stay off the public site.
- **Leads → site visits:** public Schedule a Visit creates a Lead with `intent=site_visit`. Confirmed calendar appointments are scheduled inside CRM (date/time/assignee), not auto-created from the popup alone.
- **CRM roles:** Super Admin, Manager, Sales Agent, Content Editor, SEO — enforced in views, not only in the UI.
- **Backup:** see `docs/PRODUCTION.md` and local folder `backups/`. Do not commit `.env`, SQLite, or media.
- **Readiness tracker:** `docs/TASK_TRACKER.md` and `LOCAL_READINESS_REPORT.md`.

## Production notes

See `docs/PRODUCTION.md` for the environment checklist, backup/restore commands, migration order, and scheduler examples. This project does not deploy, apply production migrations, or install cron jobs by itself.

Set `DJANGO_ENV=production` and a 50+ character `DJANGO_SECRET_KEY` on the host. `DEBUG` is off in production mode; missing secrets fail startup. SQLite is for local development; PostgreSQL is selected when `DATABASE_URL` starts with `postgres`.
