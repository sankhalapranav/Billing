# Production Database Backup & Restore Runbook

**Status: BLOCKED — REQUIRES AUTHORISED PRODUCTION ACCESS.**
This Claude Code session does not hold Neon/Render production credentials
(`DATABASE_URL`, Render dashboard access, or Neon project access) and will
not request, request bypass of, or attempt to infer them. Nothing in this
document was run against production. It is the exact runbook for someone
who does hold that access to execute and then fill in the evidence table
in §6.

## 0. Why this is mandatory before deploying this release

This backend has **no Alembic migrations**. Schema changes are applied
automatically, in-process, every time the app starts
(`backend/app/main.py` → `lifespan()` → `Base.metadata.create_all(engine)`
then `run_light_migrations()` in `backend/app/db.py`). `run_light_migrations`
walks every ORM model, and for any column present in code but missing in
the live database it runs `ALTER TABLE ... ADD COLUMN ...` directly against
whatever `DATABASE_URL` points at — in production, that is the Neon
Postgres instance Render injects the connection string for.

**Practical consequence:** there is no separate "run the migration" step to
review or approve. Deploying this release candidate's backend code to
Render and letting it restart *is* the migration, applied immediately and
automatically, with no built-in rollback other than restoring from a prior
backup. This is exactly why the product owner's backup gate is non-negotiable
and must happen **before** the new backend image is deployed, not after.

Schema changes this release candidate will apply on next production
restart, relative to whatever is currently live (confirm exact current
production schema state against this list, since this session cannot see
production directly):
- New table `manufacturer_requests` (manufacturer-request/superadmin-approval
  workflow).
- New column `users.is_superadmin` (`BOOLEAN`, added with no default via
  `ALTER TABLE`, so pre-existing rows get `NULL`/falsy; the app then
  explicitly sets it `TRUE` on the seeded `admin` account at startup — see
  `backend/app/seed.py::_seed_admin_user`).
- Any other model columns/tables added in earlier phases of this
  development arc that have not yet been deployed to production — this
  session cannot confirm what is currently live in Neon without access;
  whoever runs this runbook should diff `backend/app/models/` against the
  actual production schema (§3) before proceeding.

## 1. Credentials and scope (read before doing anything else)

- `DATABASE_URL` for the production database is held in the Render
  dashboard (Environment tab for the `pushkar-irrigation` service), not in
  this repository (`render.yaml` explicitly keeps it `sync: false`, i.e.
  Render holds the value, nothing to look up in git).
- Never paste the full `DATABASE_URL`, its password component, or any Neon
  API key into a terminal that logs to a shared/CI log, a commit, or this
  document. Every command below reads the connection string from an
  environment variable (`$PROD_DATABASE_URL`) rather than inlining it, and
  that variable must only be set in the operator's own shell, never
  exported into a script that gets committed.
- Never run any command below with a restore **target** that is the
  production connection string. The restore target must always be a
  separate database (a fresh Neon branch, or a throwaway local/staging
  Postgres instance).

## 2. Pre-backup checklist

1. Confirm the Render service is currently serving the *previous* (not
   this) release — i.e. do this before deploying the new backend image.
2. Confirm you are looking at the production Neon project, not a dev/test
   branch of it (check the project/branch name in the Neon console).
3. Note the current date/time (UTC) and the production commit SHA
   currently deployed (Render dashboard → Deploys).

## 3. Creating the backup

Two options; Neon's own branching is faster and recommended as the primary
safety net, with `pg_dump` kept as a portable, file-based second copy.

### 3a. Neon branch snapshot (recommended, near-instant, copy-on-write)

In the Neon console (or via the Neon CLI if installed and authenticated):

```bash
# Via Neon CLI (requires `neon auth` to already be configured by the operator)
neon branches create \
  --project-id <NEON_PROJECT_ID> \
  --name "pre-v1.1.0-backup-$(date -u +%Y%m%dT%H%M%SZ)" \
  --parent main
```

This creates an instant, consistent, point-in-time copy-on-write branch of
the production database as of that moment — its own connection string,
fully queryable, at negligible storage cost until data diverges. This branch
*is* the backup; keep it until the release is confirmed stable, and it also
doubles as the "separate test database" required in §4/§5 below (restore
testing can be run against a *second* branch created from this one, so the
backup branch itself is never touched).

### 3b. `pg_dump` file-based backup (portable, offline copy)

```bash
export PROD_DATABASE_URL='<set this only in your own shell, never in a script>'

pg_dump "$PROD_DATABASE_URL" \
  --format=custom \
  --no-owner --no-privileges \
  --file="pushkar_prod_backup_$(date -u +%Y%m%dT%H%M%SZ).dump"
```

- `--format=custom` produces a compressed, `pg_restore`-only archive (not
  plain SQL), which is what §4/§5 below use.
- Store the resulting `.dump` file somewhere access-controlled and durable
  (not this repository, not a world-readable bucket). Record its storage
  location and the person responsible for it in §6.

## 4. Verifying backup integrity

```bash
# Lists the archive's table of contents without touching any database —
# confirms the dump file is not truncated/corrupt and lists what it contains.
pg_restore --list "pushkar_prod_backup_<timestamp>.dump" | tee backup_contents.txt

# Sanity checks on the listing:
grep -c "TABLE DATA" backup_contents.txt   # should be > 0, roughly one per app table
grep "manufacturer_requests\|users\|businesses" backup_contents.txt
```

If `pg_restore --list` fails to parse the file, the dump is corrupt/truncated
and must be re-taken (§3b) before proceeding — do not attempt restore with a
dump that failed this check.

## 5. Restoring into a separate test database (never production)

### 5a. If using a Neon branch (§3a)

Create a second branch *from the backup branch* to test restore/rollback
without ever touching the backup branch or production:

```bash
neon branches create \
  --project-id <NEON_PROJECT_ID> \
  --name "restore-verify-$(date -u +%Y%m%dT%H%M%SZ)" \
  --parent "pre-v1.1.0-backup-<timestamp>"
```

Get that new branch's connection string from the Neon console/CLI and use
it as `$RESTORE_TARGET_URL` in §5c.

### 5b. If using a `pg_dump` file (§3b), restoring into a throwaway Postgres

Point `RESTORE_TARGET_URL` at a **brand-new, empty** database you control —
a local Postgres instance, a disposable Neon branch created empty, or a
staging database. Never the production connection string.

```bash
export RESTORE_TARGET_URL='<a separate, non-production database>'

pg_restore \
  --dbname="$RESTORE_TARGET_URL" \
  --no-owner --no-privileges \
  --clean --if-exists \
  "pushkar_prod_backup_<timestamp>.dump"
```

### 5c. Checking the restored database

Run against `$RESTORE_TARGET_URL` (or the Neon restore-verify branch's
connection string), never against production:

```sql
-- Tables and row counts exist as expected
SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1;
SELECT count(*) FROM businesses;
SELECT count(*) FROM users;
SELECT count(*) FROM manufacturer_requests;   -- new table added this release
SELECT count(*) FROM farmers;                 -- adjust to this schema's actual table names

-- Indexes present
SELECT indexname, tablename FROM pg_indexes WHERE schemaname = 'public' ORDER BY 2, 1;

-- Spot-check a handful of real-looking records rather than just counts
SELECT id, username, is_superadmin FROM users LIMIT 5;
SELECT id, name, business_id FROM manufacturer_master_entries LIMIT 5;  -- adjust to actual table name
```

Confirm: table count matches expectations, row counts are non-zero and
plausible, the new `manufacturer_requests` table and `users.is_superadmin`
column are present, and no constraint/foreign-key errors were raised during
restore.

## 6. Evidence to record (fill in when this runbook is actually executed)

| Field | Value |
|---|---|
| Backup date/time (UTC) | _(blank)_ |
| Production database identifier (Neon project/branch) | _(blank)_ |
| Backup method used (Neon branch / `pg_dump`) | _(blank)_ |
| Backup storage location | _(blank)_ |
| Integrity check result (`pg_restore --list` / branch created) | _(blank)_ |
| Restore target (must not be production) | _(blank)_ |
| Restore result | _(blank)_ |
| Tables/rows/indexes verified (summary) | _(blank)_ |
| Responsible person | _(blank)_ |
| Approval to proceed with production deploy | _(blank)_ |

## 7. After a verified backup — deploying this release

Only once §6 is fully filled in with a successful restore verification:
deploy the new backend image to Render as normal (push/merge triggers
Render's own build, or trigger it manually from the Render dashboard). The
next cold start will run `run_light_migrations()` and apply the schema
changes listed in §0 automatically. If anything looks wrong afterward, the
Neon branch from §3a (or the `pg_dump` file from §3b) is the rollback path —
restoring *that* data into a fresh database and repointing `DATABASE_URL`
at it (with Render support/console access), not by attempting to reverse
individual `ALTER TABLE` statements by hand.
