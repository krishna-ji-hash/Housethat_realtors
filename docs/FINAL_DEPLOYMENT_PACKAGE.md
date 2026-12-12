# Final Deployment Package

Portable HouseThat Realtors release for a **future** domain and host.

## Location

Packages are written to:

`D:\HouseThat_Deployment\HouseThat_Release_YYYY-MM-DD_HH-MM-SS\`

**Current verified package:**

`D:\HouseThat_Deployment\HouseThat_Release_2026-12-12_11-27-43`

| Artifact | Approx size | SHA-256 (prefix) |
|----------|-------------|------------------|
| Application source zip | ~10.5 MB | `077cf824…` |
| Private SQLite | ~2.1 MB | `efcc11bb…` |
| Media zip | ~1003 MB (4946 files) | `5162fa48…` |
| Git bundle | ~6.3 MB | `acf5e045…` |
| Package total | ~1022 MB | see `MANIFEST.json` |

Packaged git HEAD: `852e25e` · Stable tag still `eaddf5e` · Domain: **NONE** · Remote: **NOT DEPLOYED**

Build with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_deployment_package.ps1
```

## Layout

| Folder | Contents |
|--------|----------|
| `01_application_source/` | `git archive` of HEAD (no `.env`, media, sqlite) |
| `02_private/` | SQLite snapshot + SHA-256 (restricted) |
| `03_media/` | Media zip + checksums |
| `04_env_templates/` | `.env.example` placeholders |
| `05_deploy_templates/` | Gunicorn/Nginx/systemd/backup/validate scripts |
| `06_git/` | Local git bundle (no remote push required) |
| `07_docs_snapshot/` | Key runbooks |
| `08_verification/` | Manifest copy / size notes |
| `MANIFEST.json` | Commits, sizes, SHA-256 digests |

## Verification expectations

- `MANIFEST.json` SHA-256 values match archives
- Tag `v1.0.0-local-stable` still points at `eaddf5e`
- Domain attachment: **NONE**
- Remote deployment: **NOT DEPLOYED**

## Related docs

- `DOMAIN_INDEPENDENT_DEPLOYMENT.md`
- `NEW_DOMAIN_SETUP_GUIDE.md`
- `QUICK_DEPLOYMENT_GUIDE.md`
- `DEPLOYMENT_PACKAGE_MANIFEST.md`
- `POSTGRESQL_MIGRATION_GUIDE.md`
