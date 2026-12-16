# Android App-Closed Background Sync — Technical Proposal (Future Work)

**Status: PROPOSAL ONLY — not implemented in v1.1.0, not to be implemented
without explicit approval.** Per the product owner's direction, this is a
separate future feature, not a reason to compromise the current reliable
foreground-sync behavior. This document exists so that when the feature is
approved, there is a reviewed design to build from rather than an ad hoc
implementation.

## 1. Current behavior (what v1.1.0 actually ships, for contrast)

`frontend/src/lib/syncEngine.ts::startSyncEngine()` runs a plain JS
`setInterval` loop plus a manual "Sync now" action in the Sync Status
screen. This only executes while the app's JS runtime is alive — i.e. while
the app is open (foreground or recently backgrounded, until Android kills
the process). There is no native Android component (no `WorkManager`, no
foreground service, no `BroadcastReceiver`) involved at all. This is simple,
predictable, and has been tested end-to-end (offline queue → reconnect →
sync → idempotent write) — that reliability is the thing explicitly not to
be put at risk by this proposal.

## 2. Why this needs a real proposal, not a quick addition

Background execution on Android is one of the most failure-prone areas of
mobile engineering: OS-level battery optimization (Doze mode, App Standby
Buckets, OEM-specific killers on Xiaomi/Samsung/etc.) can silently prevent
scheduled work from running at all, and a naive implementation can either
(a) never actually run in the background on real devices, giving a false
sense of reliability, or (b) run too aggressively and drain battery, which
is worse than the current honest "sync while open" model. This is exactly
why it must be validated on real hardware before shipping, per the product
owner's instruction.

## 3. Proposed architecture

### 3a. Scheduling: Android `WorkManager`

Use `androidx.work.WorkManager` via a small native Capacitor plugin (no
existing Capacitor plugin wraps WorkManager directly as of this writing —
`@capacitor/background-runner` is the closest first-party option and should
be evaluated first before writing a fully custom plugin, since it already
wraps a JS-callable background task runner on Android).

- A periodic `WorkRequest` (minimum interval Android allows for periodic
  work is 15 minutes) or, preferably, triggered opportunistically via a
  `Constraints`-gated one-off `WorkRequest` enqueued when:
  - the outbox has pending items, and
  - network becomes available (network-type constraint), and
  - (optionally) battery is not low (`setRequiresBatteryNotLow(true)`).
- `WorkManager` itself handles OS-imposed backoff/retry and survives app
  process death and device reboot (if `setRequiresDeviceIdle`/boot
  constraints are configured correctly), which a hand-rolled
  `AlarmManager` + `BroadcastReceiver` approach would not get for free.

### 3b. What the background worker actually does

Reuse the **existing** outbox-flush logic in `syncEngine.ts` rather than
writing a second, divergent sync implementation:
- The native Worker wakes up, confirms network connectivity, and either (a)
  invokes the same JS sync logic via a headless WebView/JS execution
  context if Capacitor's background-runner approach is used (it runs a
  separate lightweight JS context, not the main app WebView), or (b)
  reimplements the outbox-drain loop natively against the same REST
  endpoints and the same local SQLite outbox table
  (`@capacitor-community/sqlite`, already a dependency) if a fully native
  Worker is chosen instead.
- Either way: the backend's existing idempotency guard (`backend/app` —
  write operations already check an idempotency key) is what makes it safe
  to retry a sync that was partially applied before the process was killed
  mid-flight. No backend change is anticipated for this reason alone — it
  already exists.

### 3c. Retry policy

- Exponential backoff via `WorkRequest.Builder.setBackoffCriteria(...)`,
  starting at WorkManager's default (~10s) up to a capped maximum (e.g. 1
  hour) rather than retrying immediately in a tight loop.
- A maximum retry count is not appropriate here (a connectivity gap could
  legitimately last days in a rural service area, which is this app's
  actual deployment context) — instead rely on the network-availability
  constraint to avoid running (and draining battery) when there is no
  connection at all, and let a successful network-available trigger retry
  indefinitely.

### 3d. Network constraints

- `Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED)` at
  minimum; consider offering a user-facing setting for "Wi-Fi only sync" vs
  "any network," since this app's users may be on limited mobile data in
  rural areas — this should be a configurable preference, not a hardcoded
  choice, and defaults to "any network" to match current (foreground)
  behavior rather than silently becoming more restrictive.

### 3e. Idempotency and conflict handling

- Already covered by the existing backend idempotency-key mechanism and
  conflict-detection-on-update logic built for the foreground offline
  engine (Phase 4 of the multi-business work). The background path must
  reuse these, not bypass them — any new sync path that skips the existing
  idempotency guard would reintroduce exactly the duplicate-write risk that
  guard was built to prevent.
- Conflicts detected during a background sync should surface the same way
  they do today (flagged for user review in the Sync Status screen) rather
  than being silently auto-resolved, since a human is not watching a
  background sync happen in real time.

### 3f. Battery optimization

- Respect Android's Doze/App Standby restrictions rather than asking users
  to disable battery optimization for this app (a common anti-pattern that
  frustrates users and gets flagged by OEM battery managers) — WorkManager
  is specifically designed to work within those restrictions by deferring
  to OS-chosen maintenance windows.
- Avoid `setRequiresDeviceIdle` unless the use case tolerates long delays;
  for this app's goal (sync reasonably promptly after connectivity
  returns), a network-triggered `WorkRequest` without that constraint is
  the better fit.

## 4. What must be validated on real hardware before this ships

This is exactly the category of work the product owner flagged as needing
real-device validation, not simulator/emulator testing:

1. Does the scheduled work actually fire within a reasonable time window on
   at least one OEM device with aggressive battery management (e.g.
   Xiaomi/MIUI, which is known for killing background work OS vendors
   "promise" will run)?
2. Battery impact over a multi-day period of realistic use (not just a
   short test session).
3. Behavior across app updates, device reboots, and the user manually
   force-stopping the app from Android settings (WorkManager work can be
   cancelled by a force-stop; confirm the app recovers gracefully on next
   foreground open rather than assuming background sync alone is
   sufficient).
4. No duplicate/corrupted records result from a sync that fires while the
   user is also actively using the app in the foreground (race between the
   existing foreground `setInterval` loop and a background Worker firing
   at the same time) — the proposal should include a simple mutex/lock
   (e.g. a local flag or `WorkManager`'s own unique-work constraints) to
   prevent both paths draining the outbox concurrently.

## 5. Explicit non-goals for this proposal

- This proposal does not touch iOS (no iOS app exists in this codebase).
- This proposal does not change the existing foreground sync behavior,
  which remains the primary, already-reliable path and must keep working
  unchanged regardless of whether/when background sync is later approved
  and built.
- This proposal does not include backend API changes — the existing
  idempotency/conflict endpoints are assumed sufficient; if real-device
  testing (§4) surfaces a gap, that would be scoped as its own follow-up,
  not assumed here.

## 6. Recommendation

Do not implement in v1.1.0. If and when approved, build it behind a
feature flag / opt-in setting (defaulting off) so it can be real-device
validated with a small group before being enabled broadly, and so the
existing foreground-sync-only behavior remains the fallback if background
sync misbehaves on a particular device/OEM.
