# Production Backup Guide

Templates: `deploy/backup_postgres.sh.example`, `deploy/backup_media.sh.example`.  
Local SQLite backups continue via `python manage.py backup_database` (optional `--media`).

## What to back up

1. PostgreSQL logical dump (`pg_dump --format=custom`)
2. `MEDIA_ROOT` tree (rsync)
3. `.env` / secret references (encrypted offline — never in Git)
4. Git commit / release tag identity
5. Optional: Nginx/systemd unit copies

## Integrity

- Write `.sha256` next to dumps.
- Record media file counts.
- Monthly restore drill into an **empty** staging database (not production).

## Retention (suggested starting point)

| Class | Retention |
|-------|-----------|
| Daily DB dumps | 14 days |
| Weekly DB dumps | 8 weeks |
| Media snapshots | 14 days incremental + weekly full |
| Off-server encrypted copy | Same as primary |

Do not enable destructive cleanup until retention is approved.

## Local Phase 5A snapshot

- Backup: `D:\HouseThat_Backups\HouseThat_Phase5A_DB_2026-12-12_11-05-20`
- Media measured ≈ **980 MB** / **4486** files (grows with uploads)

## Alerts

Notify on non-zero backup script exit codes (email/SMS only after ops tooling exists). Until then, rely on systemd/cron mail and log review.
