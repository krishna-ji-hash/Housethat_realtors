# Server Requirements — HouseThat Realtors

Figures below mix **measured local sizes** with **estimates** for small-team CRM + brochure site traffic.

## Measured (local workstation snapshot, 2026-12-12)

| Asset | Measured |
|-------|----------|
| SQLite DB | ~2.1 MB |
| MEDIA_ROOT | ~980 MB / 4486 files |
| Isolated collectstatic output | ~8.2 MB / 188 files |
| Phase 2 full backup archives (prior) | ~826 MB primary (dominated by media zip) |
| Python deps | Django 5.2+/6.x line, Pillow, psycopg, dj-database-url; prod adds Gunicorn |

## Estimates (not traffic forecasts)

| Component | Guidance |
|-----------|----------|
| App workers | Start 2–3 sync Gunicorn workers on 2 vCPU |
| App RAM | 1–2 GB for app+OS headroom initially |
| PostgreSQL RAM | 1 GB+ shared_buffers planning for small DB |
| Disk | 20 GB OS + **≥5 GB** free for media growth/backups (media already ~1 GB) |
| CPU | 2 vCPU staging; 2–4 vCPU initial production |

## Recommended profiles

### Minimum practical staging
- 2 vCPU / 2–4 GB RAM / 40 GB SSD  
- Nginx + Gunicorn + Postgres on one VM  
- Basic auth + noindex  

### Initial production
- 2–4 vCPU / 4–8 GB RAM / 80 GB+ SSD  
- Daily off-server backups  
- Separate staging VM preferred  

### Future scale
- Split Postgres; object storage for media; more workers behind load balancer — **only if measured load requires it**

## Non-goals

No enterprise cluster, no Celery/Redis unless later architecture approval, no assumed CDN purchase.
