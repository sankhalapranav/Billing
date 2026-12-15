# Offline Sync Guide

How this app behaves with no internet connection, and how it catches
back up once one returns. Three independent pieces: a write queue, a
read cache, and server-side conflict/idempotency protection. All three
are business-partitioned (see `MULTI_BUSINESS_GUIDE.md`) — nothing here
can leak a write or a cached read across a business-switch boundary.

## 1. Writing offline: the outbox

`frontend/src/lib/offlineOutbox.ts` is an IndexedDB-backed queue
(database `pk_offline`), used only by `api/client.ts` and
`syncEngine.ts` — a page never touches it directly, it just calls
`api.post`/`api.put` with `{ queueOffline: true, label: "..." }` as
always, opt-in per call site (not inferred from the URL, since not
every write is safe to queue — see §4).

- A queued **create** gets a negative placeholder `id` immediately, so
  `const f = await api.post(...); use(f.id)` keeps working against a
  real-looking object until the real id comes back from a sync — later
  offline writes can chain off that placeholder (e.g. a scheme file
  created offline referencing a farmer also created offline), and
  `resolveLocalIds` swaps every placeholder for its real id once that
  farmer actually syncs.
- Every entry records which **business** was active at the moment it
  was queued (`businessId`), sent back as the replay's own
  `X-Business-Id` header. This is deliberate, not incidental: without
  it, a write queued while Business A was active would silently replay
  against whichever business happened to be active by the time a
  connection came back, for anyone belonging to more than one business
  — a real bug found and fixed in Phase 4 (see `TEST_REPORT.md` §10),
  live-verified under exactly that "switch business while offline"
  scenario.
- Every entry carries its own `idempotencyKey`, sent as the replay's
  `Idempotency-Key` header (see §3) — a dropped connection after the
  server already committed, followed by a retry, can never double-post.

`syncEngine.ts` replays the queue in creation order (`seq`) whenever:
the app goes from offline to online, a new entry is added while already
online, or a 30-second periodic check finds the connection up. A
successful sync run ends with a blanket `queryClient.invalidateQueries()`
(no key filter) so every on-screen query refetches the server's current
state once there's something new to see.

The Sync Status screen (`frontend/src/pages/SyncStatus.tsx`) lists
every pending/failed/conflicted entry, and shows which business each
one belongs to whenever the signed-in account has more than one.

## 2. Reading offline: the local cache

`frontend/src/lib/readCache.ts` is a separate concern from the outbox —
a durable copy of every successful **GET** response, so a page that's
already been visited once still shows real data with no connection,
not just an error. Wired into `api/client.ts` itself: every successful
GET writes through on its way out, and the one place a GET currently
throws `OfflineError` checks this cache first.

- Keyed by `${businessId ?? "none"}:${path}` — the raw request path,
  not an entity model — so **no page needed any change** to get this;
  any `useQuery(() => api.get(path))` already in the app benefits
  automatically. A cache miss still throws the same honest
  `OfflineError` as before; a hit returns the last real response that
  path actually produced for that business.
- Backend is chosen once, at first use: a real on-device **SQLite**
  file on native Android (`readCacheSqlite.ts`, via
  `@capacitor-community/sqlite`), **IndexedDB** everywhere else (web,
  the Windows desktop build's own browser window, and Android's webview
  as a fallback if the native plugin can't initialise — a missing cache
  backend is never a crash, just a quieter offline experience that
  session).
- Pruned once per app session (not on every write): anything older than
  30 days is dropped, so a device that goes a long time between visits
  doesn't grow this forever.

## 3. Idempotency (never double-post)

`app/main.py`'s `idempotency_guard` middleware is opt-in: a request
with no `Idempotency-Key` header behaves exactly as it always did.
When present (every outbox replay sends one), the first successful
response for that key is cached (`IdempotencyRecord`, deliberately
global — its keys are client-generated UUIDs, so there is no
cross-tenant path through it even without a `business_id`) and replayed
verbatim on any retry of the same key, instead of re-running the
handler. A failed attempt (4xx/5xx) is **not** cached, so a genuine
validation error stays free to actually retry once fixed.

## 4. What's deliberately NOT queued offline

`quotations.py`'s "Convert to Invoice" is online-only by design, not an
oversight: it allocates the real, sequential invoice number and posts a
stock movement server-side. An offline-queued write's optimistic
response is built by echoing its own request body back — there is no
body here to echo an `{invoice_id}` out of, and more fundamentally, a
document number can never be safely assigned optimistically on a
device that might stay offline for hours (two devices would race for
the same number the moment both reconnected).

## 5. Conflict detection (concurrent edits)

A PUT whose body still carries the `updated_at` it was loaded with —
true of `Farmer`, `Quotation`, `LandParcel` and `SchemeFile` — asks the
server to check nothing else saved first
(`app/services/conflict.py::check_not_modified_since`). This is fully
generic on the frontend side: `api/client.ts`'s `withExpectedUpdatedAt`
appends `?expected_updated_at=...` to **any** PUT whose body has an
`updated_at` field, online or replayed from the outbox — extending this
to a new record type only ever needed adding the field to that
record's own `*Out` schema, never a frontend change.

A real conflict returns **409**, never a silent overwrite, with the
record's current state in the body so the person can see what actually
changed: `{"message": "...", "current": {...}}`. (A 409's body being an
object rather than a plain string was itself a small frontend display
bug, fixed in Phase 5 — see `TEST_REPORT.md` §11.)

## 6. What this does not cover

There is no background sync while the app is fully closed or the phone
is asleep — `startSyncEngine()` only runs while the JS context is
alive (reconnect events, the 30-second interval, or the app being
reopened). This was looked at and deliberately not built in Phase 6: a
real OS-level background task can't be verified without a physical
Android device, and getting the battery-optimisation interaction wrong
risks a worse regression than the current, honestly-documented
behaviour of "syncs promptly whenever the app is open." See
`TEST_REPORT.md` §12.
