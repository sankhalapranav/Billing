# Pushkar Irrigation ERP — v1.1.0 Release Sign-off Checklist

**Status: DRAFT — not yet approved for release.**

This document separates (A) what has been checked and by whom, (B) what is
still outstanding and mandatory before production release, and (C) what is
explicitly a future feature and **not** a release blocker. It ends with a
single Go / No-Go decision field that only the responsible person(s) should
fill in.

| Field | Value |
|---|---|
| Release candidate branch | `claude/keen-pasteur-603k79` |
| Release candidate commit | `58ea962678f7a116371d3609f98ee9b5da4bcbc4` |
| Document created | 2026-12-16 |
| Existing `v1.1.0` git tag | points to `6f34d534746a19db94359be252a70f0daca266d0` (2026-12-08) — **34 commits behind** the release candidate commit above. The tag must be moved to the final release commit (or a new tag cut) before this is called "v1.1.0" — see §C. |

**Freeze in effect:** per the product owner's direction, this release
candidate is frozen. No new features or non-essential schema changes are to
be made before sign-off. Everything below is documentation/verification
only.

---

## A. Passed checks (automated, self-reported by this development session)

**Important caveat, stated plainly:** every result in this section was
produced and reported by the Claude Code agent working in its own sandbox
in this session. It has **not** been independently re-run by a human
reviewer, and this repository currently has **no CI workflow** that runs
the backend test suite or frontend build on push (`.github/workflows/`
only contains `build-android.yml`, `build-windows-installer.yml`,
`build-windows.yml`, and `keep-warm.yml` — none of them run `pytest` or
`tsc`/`vite build`). So there is no third-party corroboration of these
numbers yet. Treat this section as "the code passed these checks when an
agent ran them, on this commit, on this date" — not as independent QA
sign-off.

| Check | Result | Commit | When |
|---|---|---|---|
| Backend test suite (`cd backend && python -m pytest -q`) | **350 passed, 0 failed** | `58ea962` | 2026-12-16, re-run fresh for this document |
| Frontend type check (`cd frontend && npx tsc --noEmit`) | **Clean, no errors** | `58ea962` | 2026-12-16, re-run fresh for this document |
| Frontend production build (`cd frontend && npm run build`) | **Succeeded** | `58ea962` | 2026-12-16, re-run fresh for this document |
| End-to-end Playwright walkthrough of the manufacturer-authorization workflow (submit → superadmin review → approve → search/authorize → cap enforcement → bypass attempts rejected) | Reported pass, run manually against local dev servers earlier in this session | `58ea962` | 2026-12-16 (same session, not re-run for this document) |

**Recommendation on this section:** either (a) accept this as sufficient
evidence for a development-sandbox sign-off, or (b) have someone outside
this session independently re-run the two commands above on this exact
commit before final Go/No-Go, and/or add a CI workflow that runs them on
every push going forward (not done now, in keeping with the freeze — this
is a suggestion for after this release, not an action taken here).

---

## B. Mandatory pre-production gates (outstanding — not yet satisfied)

These are the two gates the product owner identified as genuinely mandatory
before production release. Both are currently **blank** — they require
real actions by a responsible person outside this coding session and must
not be fabricated.

### B1. Database backup and restore verification

**Rule: restoration must never be tested against the production
database.** Restore only into a separate, disposable target (a fresh local
DB, a staging environment, or a scratch copy of a production export).

| Field | Value |
|---|---|
| Backup date/time | _(blank — fill in)_ |
| Database identifier (which DB / environment was backed up) | _(blank)_ |
| Backup method/location | _(blank)_ |
| Restore target (must not be production) | _(blank)_ |
| Restore result (success/failure, row counts or spot checks) | _(blank)_ |
| Responsible person | _(blank)_ |
| Notes / anomalies | _(blank)_ |

### B2. Physical-device acceptance testing

Real-device testing, not emulator/simulator-only, before claiming Windows
or Android release readiness.

| Platform | Device model | OS version | App version/build | Test result | Defects found | Screenshots | Tested by | Date |
|---|---|---|---|---|---|---|---|---|
| Windows | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ |
| Android | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ | _(blank)_ |

_(Add additional rows if testing more than one device per platform.)_

---

## C. Repository housekeeping

| Item | Status |
|---|---|
| Current branch | `claude/keen-pasteur-603k79`, clean working tree, up to date with `origin/claude/keen-pasteur-603k79` as of this document |
| Existing `v1.1.0` tag target | `6f34d53` (2026-12-08) — **does not include** this release candidate's 34 commits of subsequent work, including the manufacturer-authorization closure in `58ea962`. **Action needed:** decide whether to move the `v1.1.0` tag to the final sign-off commit, or cut it as `v1.1.1`/next version instead, once Go is decided. Not done in this document — tagging/pushing is a git change and is left for the explicit go-ahead. |
| Orphaned remote branches observed | `origin/claude-diag-presplash`, `origin/claude-diag-kotlinfix` — appear to be diagnostic branches from earlier debugging, not referenced by any open work in this session. Recommend confirming they're unused before deleting; not deleted here. |
| Other remote branches present | `origin/claude/friendly-planck-gkefvz`, `origin/claude/funny-bell-mrs9sb`, `origin/claude/sharp-babbage-99do7l`, `origin/dotnet-port`, `origin/main-android-workflow` — not investigated as part of this document; listed for awareness only. |

---

## D. Deferred features (explicitly NOT release blockers)

Per the product owner's direction, these are intentionally out of scope for
this release and should not hold up sign-off:

- **Hydraulic/pump-sizing calculations** — deferred product feature.
- **Multiple saved drip-irrigation designs per land** — deferred product
  feature.
- **Android app-closed background sync** — a separate future feature. The
  current reliable foreground-sync behavior is not to be compromised or
  reworked to chase this; it is future scope, not a defect in the current
  release.

---

## E. Go / No-Go decision

To be completed only by the responsible person(s) once sections B and C are
resolved.

| Field | Value |
|---|---|
| Decision | ☐ Go &nbsp;&nbsp; ☐ No-Go &nbsp;&nbsp; ☐ Conditional Go |
| Conditions (if conditional) | _(blank)_ |
| Decided by | _(blank)_ |
| Date | _(blank)_ |
| Signature / approval | _(blank)_ |

---

*This document intentionally leaves fields blank rather than estimating or
fabricating values. Related background: `MULTI_BUSINESS_GUIDE.md`,
`MANUFACTURER_AND_GST_CONFIGURATION.md`, `USER_ROLES_AND_PERMISSIONS.md`,
and the manufacturer-bypass closure report earlier in this session
(commit `58ea962`).*
