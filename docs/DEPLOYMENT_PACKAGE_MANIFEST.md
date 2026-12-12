# Deployment Package Manifest (living index)

This file describes what each release package must contain. Per-release digests live in that package’s `MANIFEST.json`.

## Required artifacts

1. Application source archive (`git archive` of packaging commit)
2. Private SQLite backup + `.sha256`
3. Media zip + zip `.sha256` (+ optional per-file list)
4. Env templates (placeholders only)
5. Deploy templates (`deploy/`)
6. Git bundle of local history
7. Docs snapshot
8. `MANIFEST.json` with:
   - release timestamp
   - `git_head`
   - `v1.0.0-local-stable` target
   - migration tip `realty.0049_location_sector_cms`
   - byte sizes and SHA-256
   - `domain_attachment: NONE`
   - `remote_deployment: NOT_DEPLOYED`

## Dependency pin source

- Runtime: `requirements.txt`
- Linux extras: `requirements-prod.txt` (includes Gunicorn)

Record installed versions on the future server with `pip freeze` after install.

## Integrity check (example)

```powershell
Get-FileHash -Algorithm SHA256 .\03_media\media_public.zip
Get-Content .\03_media\media_public.zip.sha256
```
