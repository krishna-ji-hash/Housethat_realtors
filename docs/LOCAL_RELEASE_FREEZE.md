# Local Release Freeze — v1.0.0-local-stable

**Freeze date:** 2026-12-11  
**Nature:** Local backup and release preservation only. No production deployment. No remote push.

## Stable release identity

| Item | Value |
|------|--------|
| Version / tag | `v1.0.0-local-stable` |
| Git branch | `main` |
| Git commit (short) | `eaddf5e` |
| Git commit (full) | `eaddf5e9e52cf417c028c4e00a0380c9d320fff3` |
| Commit subject | Document final local QA and security acceptance results. |
| Database migration tip | `realty.0049_location_sector_cms` |
| Settings module | `config.settings` |

## Automated verification at freeze

| Check | Result |
|-------|--------|
| `manage.py check` | 0 issues |
| `makemigrations --check --dry-run` | No changes detected |
| `manage.py test` | **306** passed, **0** failed, **0** skipped |
| Prior CRM viewport matrix | **138/138** (from Final QA; not re-run in Phase 2) |
| Django system check | Clean |

## Backup verification

| Artifact | Path / name | Result |
|----------|-------------|--------|
| Backup folder | `D:\HouseThat_Backups\HouseThat_Backup_2026-12-11_18-12-43` | Created |
| Source ZIP | `source/housethat-realtors-source.zip` | Openable; `testzip` clean |
| Git bundle | `git/housethat-realtors.bundle` | `git bundle verify` OK |
| Database | `database/db.sqlite3` | SQLite backup API; integrity `ok` |
| Isolated DB restore | Temporary copy + ORM | OK; tip `realty.0049_location_sector_cms` |
| Media ZIP | `media/housethat-media.zip` | Openable; **3796** files; `testzip` clean |
| Config | `config/RESTORE_CONFIG.json` + `pip_freeze.txt` + `.env.example` | No live secrets included |
| Manifest | `MANIFEST.json` | SHA-256 recorded for primary archives |

See `docs/BACKUP_AND_RESTORE.md` and the backup `MANIFEST.json` for checksums and sizes.

## Functionality preservation confirmation

Frozen without application code changes in Phase 2:

- Compare remains RERA-only (no builder in compare UI/JSON)
- Location-based Sector CMS retained
- Canonical public detail: `/properties/<slug>/`
- Showcase: `/project/<slug>/` with noindex + canonical (no hard 301)
- Website and CRM design unchanged in this phase
- Working database and media not flushed or rewritten (backup copies only)

## Remaining limitations

- Full “extract zip → new machine → first request” recovery drill was **not** executed end-to-end; archive + DB/ORM verification **was**.
- No live `.env` existed at backup time; operators must recreate secrets privately.
- Media archive is large (~846 MB compressed); ensure destination disk capacity.
- Prior CRM responsive evidence remains under gitignored `backups/crm-qa-20261211/`.

## Production-only pending tasks

HTTPS, PostgreSQL cutover, live SMTP, cron, WhatsApp/SMS, hosting, remote Git push, production pen-test.

## Phase 2 rule confirmation

Documentation and backup artifacts only. **No** models/views/templates/CSS/JS/business-logic changes during this freeze phase.
