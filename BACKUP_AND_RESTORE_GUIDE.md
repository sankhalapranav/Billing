# Backup and Restore Guide

**Current status: no backup has actually been taken or verified yet.**
This is brief §7.2's own "mandatory blocker" — authorised production
database access has never been available to this development
environment, so nothing below past §1 has been executed, only
documented as the plan to execute once access exists. Nothing in this
document should be read as "backups are handled" — they are not, yet.

## 1. What the production database actually is

Production (`render.yaml`, `app/db.py`) is a **Neon Postgres** database,
reached only via the `DATABASE_URL` environment variable — deliberately
kept out of the repo (`render.yaml`'s own `sync: false`) since it's a
real secret, a live connection string with credentials. This sandbox's
own environment has never had this variable set and has no network path
to Neon or Render even if it did; every backend command referenced
elsewhere in this project's docs (`pytest`, local dev servers) runs
against a throwaway local **SQLite** file instead (`app/db.py` falls
back to `sqlite:///...` whenever `DATABASE_URL` is unset) — a
structurally different database engine, not a smaller copy of
production. Nothing learned by testing against SQLite substitutes for
actually backing up and restoring the real Postgres database.

## 2. The plan, once access exists

1. **Obtain authorised production database access** — either a
   connection string handed to whoever is doing this work, or the
   person with Neon/Render dashboard access performs the steps below
   themselves. This is the actual blocker; nothing past this point can
   happen without it.
2. **Take a complete backup.** Neon's own dashboard has a one-click
   backup/branch feature (a point-in-time branch is effectively a full
   snapshot); the portable equivalent is `pg_dump --format=custom
   "$DATABASE_URL" -f backup.dump` from any machine that can reach it.
3. **Verify the backup is actually restorable** — not just that the
   command exited 0. Spin up a throwaway Postgres instance (a local
   Docker container is enough) and run `pg_restore --dbname=<throwaway>
   backup.dump`, then spot-check that the restored data matches: row
   counts on a few key tables (`businesses`, `farmers`, `invoices`),
   and that a couple of real records read back correctly.
4. **Document the exact rollback procedure** actually used (which
   command, which Neon/Render feature, how long it took) — this becomes
   the real, tested procedure for next time, not a generic "restore from
   backup" placeholder.
5. **Only then** approve running a schema migration against production.
   This app has no Alembic (`run_light_migrations`, `app/db.py`, is a
   lightweight "add missing columns" helper, not a full migration
   framework with its own rollback) — see §3.

## 3. Why this matters more than usual here

`run_light_migrations()` only ever **adds** tables/columns; it never
drops or renames one, specifically so an old client/code version
reading a newer database doesn't break outright. This means a schema
mistake can't be "undone" by the migration tooling itself — the only
real undo is a verified restore from the backup in §2. Never run a
destructive migration (a manual column drop/rename, a bulk data
correction) against production without that verified recovery path
already in hand.

## 4. What regular ongoing backups should look like

Not yet decided or scheduled — this needs the same production access as
§2. Candidates once access exists: Neon's own automated point-in-time
recovery (check what the current plan actually includes — free tiers
often have a much shorter retention window than a paid one), or a
scheduled `pg_dump` via a cron job / GitHub Actions workflow on a
schedule, uploaded somewhere durable (not this repo). Whichever is
chosen, it should be verified with an actual restore test (§2 step 3)
at least once before being trusted, and periodically after.
