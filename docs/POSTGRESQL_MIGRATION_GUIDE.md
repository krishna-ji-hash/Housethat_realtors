# SQLite → PostgreSQL Migration Guide

**Local SQLite remains the working development database. Do not migrate it in Phase 5A.**

## Compatibility already in the app

- `DATABASE_URL` starting with `postgres` selects PostgreSQL via `dj-database-url` + `psycopg`.
- Models use standard Django fields (`JSONField`, FKs, uniques, `BigAutoField`).
- Time zone: `Asia/Kolkata` with `USE_TZ=True`.
- Driver present in `requirements.txt`.

**Status:** driver/settings path = COMPLETE AND VERIFIED LOCALLY.  
**Live data migration** = REQUIRES HOSTING ACCESS + SERVER TESTING.

## Recommended procedure (future)

1. Create empty PostgreSQL database and role (staging first).
2. Set `DATABASE_URL` on the target host; confirm `python manage.py check`.
3. Run `python manage.py migrate` on the empty Postgres DB (creates schema + `django_migrations`).
4. Export SQLite data without breaking sequences:

### Option A — Django dumpdata / loaddata (application-level)

```bash
# On source (or a frozen copy of SQLite):
python manage.py dumpdata --natural-foreign --natural-primary \
  -e contenttypes -e auth.permission -e sessions \
  --indent 2 -o housethat-data.json

# On target with DATABASE_URL=postgres… after migrate:
python manage.py loaddata housethat-data.json
```

Verify:

```bash
python manage.py showmigrations
# Compare counts for projects, builders, locations, leads, site visits,
# articles, users, CRM MFA devices, placements, amenities, CMS pages.
```

### Option B — `pgloader` / ETL (DBA-led)

Use only with a DBA review. Reset PostgreSQL sequences after import (`setval`).

## Must preserve

- Projects / placements / images metadata  
- Builders / locations / sector CMS fields  
- Users, groups, permissions, MFA devices  
- Leads, notes, follow-ups, site visits  
- Articles, slides, SEO tables  
- CompanyPage / SiteSetting / SiteSection  
- Migration history consistency (`realty` through **0049**)

## Verification checklist

| Check | Pass criteria |
|-------|----------------|
| `showmigrations` | Same applied graph as freeze |
| Record counts | Match pre-migration inventory snapshot |
| FK integrity | No orphan leads/visits |
| Login + MFA | Staff can authenticate |
| Media paths | Files exist under `MEDIA_ROOT` for DB names |
| Public pages | Property canonical URLs resolve |

## Rollback note

Restoring an old SQLite file onto a host that already accepted new Postgres writes loses those writes. Prefer forward-fix + backup restore of Postgres dumps (`PRODUCTION_BACKUP_GUIDE.md`).
