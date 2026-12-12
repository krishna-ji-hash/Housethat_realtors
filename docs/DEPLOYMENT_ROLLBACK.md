# Deployment Rollback Procedure

## Principles

- Code rollback ≠ database rollback.
- New leads/visits created after cutover must not be discarded without an explicit business decision.
- Prefer reverse migration only when Django migrations are reversible and tested on staging.

## Application code rollback

1. Stop Gunicorn (`systemctl stop housethat`).
2. Deploy previous known-good release (git tag/commit or artifact).
3. Keep the **same** database unless schema is incompatible.
4. Restart Gunicorn; verify `/` and CRM login.

If the new release applied irreversible migrations:

- Forward-fix the issue on a hotfix branch, **or**
- Restore Postgres dump taken **immediately before** migrate, accepting loss of post-migrate data.

## Database rollback

1. Take a fresh dump **before** restoring anything older.
2. Restore `pg_restore` into a maintenance window only after written approval.
3. Re-sync media if DB references files that no longer exist (or restore media snapshot from the same stamp).

## Staging first

Always rehearse rollback on staging using a copy of production-sized data when possible.

## Local tag reference

Stable local freeze: `v1.0.0-local-stable` → `eaddf5e`.  
Deployment preparation commits after that tag are documentation/config only unless future phases change application code under approval.
