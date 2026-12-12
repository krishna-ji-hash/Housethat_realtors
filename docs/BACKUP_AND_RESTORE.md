# Backup and Restore — HouseThat Realtors (Local)

This document describes the Phase 2 local release backup created outside the repository and how to recover from it.

## Backup location

Primary verified backup (this freeze):

`D:\HouseThat_Backups\HouseThat_Backup_2026-12-11_18-12-43`

Earlier operational copies may also exist under `D:\Housethat-Realtors\backups\` (gitignored). Prefer the `HouseThat_Backups` tree for full release recovery.

The backup root is **outside** the Git working tree and is not tracked by Git.

## Backup directory structure

```
HouseThat_Backup_YYYY-MM-DD_HH-MM-SS/
  MANIFEST.json
  README.txt
  source/
    housethat-realtors-source.zip
    source_archive_meta.json
  git/
    housethat-realtors.bundle
  database/
    db.sqlite3
    db_integrity.json
  media/
    housethat-media.zip
    media_archive_meta.json
    media_inventory.json
  config/
    RESTORE_CONFIG.json
    pip_freeze.txt
    .env.example
  verification/
    archive_verification.json
    isolated_django_model_check.json
```

## What was verified vs not claimed

| Level | Status |
|-------|--------|
| Archive open / ZIP `testzip` / SHA-256 | Verified |
| `git bundle verify` | Verified |
| SQLite `PRAGMA integrity_check` on backup + isolated copy | Verified |
| Django ORM counts against isolated DB copy | Verified |
| Full extract → venv → runserver end-to-end recovery drill | **Not claimed** in this freeze (optional follow-up) |

## Source code recovery

1. Create an empty recovery folder (do not overwrite the live project unless intentional).
2. Extract `source/housethat-realtors-source.zip` into that folder.
3. Recreate virtualenv and install dependencies:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Or align exact versions from `config/pip_freeze.txt`.

4. Restore database and media (sections below).
5. Copy `.env.example` to `.env` and set private local values (secrets are **not** in the backup archives).

## Git bundle recovery

To recreate repository history from the bundle:

```bat
git clone D:\HouseThat_Backups\HouseThat_Backup_2026-12-11_18-12-43\git\housethat-realtors.bundle HouseThat-Restore
cd HouseThat-Restore
git checkout main
git log -1
```

Verify tip commit matches the freeze: `eaddf5e` / `eaddf5e9e52cf417c028c4e00a0380c9d320fff3`.

Validate bundle without cloning:

```bat
git bundle verify D:\HouseThat_Backups\HouseThat_Backup_2026-12-11_18-12-43\git\housethat-realtors.bundle
```

## Database restoration

Working database for the live app: `D:\Housethat-Realtors\db.sqlite3` (SQLite).

Backup file: `database/db.sqlite3` (created with the SQLite online backup API for consistency).

**Isolated verify (safe):**

1. Copy `database/db.sqlite3` to a temporary path.
2. Run `PRAGMA integrity_check;` (expect `ok`).
3. Optionally point a temporary Django settings module at the copy and query models.

**Restore into an application tree (destructive to that tree’s DB — stop the server first):**

1. Stop `runserver` / any process holding the DB.
2. Copy the current `db.sqlite3` aside if you may need to roll back.
3. Replace `db.sqlite3` with the backup file.
4. Run:

```bat
python manage.py showmigrations
python manage.py check
```

Expect realty migration tip **`0049_location_sector_cms`**.

Do **not** run `flush`, `migrate --run-syncdb` resets, or delete live business data.

## Media restoration

1. Extract `media/housethat-media.zip`.
2. Place contents so application `MEDIA_ROOT` is the extracted `media/` directory (preserve relative paths inside the archive; entries are prefixed with `media/`).
3. Compare file count to `media_archive_meta.json` / `media_inventory.json` (freeze: **3796** files).

Do not resize or recompress originals during restore.

## Environment configuration recovery

See `config/RESTORE_CONFIG.json`:

- Python / Django versions recorded at backup time
- Settings module: `config.settings`
- Environment **variable names** only (from settings + `.env.example`)
- Startup commands

**Secrets:** No live `.env` was present at backup time; no credentials are stored in the release archives. Recreate secrets privately. Never commit `.env`.

## Dependency installation

```bat
pip install -r requirements.txt
```

For an exact frozen set, use `config/pip_freeze.txt`.

## Local server startup

```bat
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

CRM: `/dashboard/login/`  
Public site: `/`

## Migration verification

```bat
python manage.py showmigrations realty
python manage.py makemigrations --check --dry-run
```

Freeze expectation: **`[X] 0049_location_sector_cms`**, no pending model changes.

## Application verification (after restore)

```bat
python manage.py check
python manage.py test
```

Spot-check: home, listing, property detail (`/properties/<slug>/`), showcase (`/project/<slug>/`), sector page, CRM login.

## Git rollback (local)

If the working tree advanced beyond the freeze tag:

```bat
git fetch --no-tags
git checkout v1.0.0-local-stable
```

Or create a branch from the tag. Do **not** force-push. Do not discard unrelated uncommitted work without an explicit decision.

## Backup integrity verification

1. Open `MANIFEST.json` and confirm SHA-256 values.
2. Recompute SHA-256 of each primary archive and compare.
3. `git bundle verify` on the bundle.
4. ZIP integrity (`testzip` / archive open).
5. SQLite integrity on `database/db.sqlite3`.

## Emergency recovery precautions

- Keep the `HouseThat_Backups` folder on a second disk if possible.
- Do not overwrite previous `HouseThat_Backup_*` directories.
- Stop writers before replacing live `db.sqlite3`.
- Never restore production from this local freeze without a separate production backup procedure.
- Do not expose customer PII from DB dumps in tickets or chat logs.
