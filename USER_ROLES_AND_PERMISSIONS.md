# User Roles and Permissions

How multi-user access actually works, from `app/services/permissions.py`
and `app/routers/businesses.py`. Covers one business at a time — see
`MULTI_BUSINESS_GUIDE.md` for how a single login can hold a different
role in each of several businesses.

## 1. Roles

A `BusinessMembership` row's `role` is one of (`ROLES` in
`app/services/permissions.py`):

| Role | Intended for |
|---|---|
| `owner` | The business's own owner. Always has every capability, unconditionally, in code — never only via the table below, so a bad override can never lock an owner out of their own business. |
| `manager` | Day-to-day management: staff, settings, audit log. |
| `accountant` | Read access to the audit log; no settings/staff changes. |
| `sales_executive` | Ordinary day-to-day use — farmers, quotations, sales. |
| `storekeeper` | Ordinary day-to-day use — stock, purchases, deliveries. |
| `data_entry_operator` | Ordinary day-to-day use — data entry only. |
| `operator` | Legacy only. Every membership created before this role system existed (and every schema default that predates it) uses this. Carries the same, empty, capability set as `data_entry_operator`. **Never offered as a choice for a new staff member or invite** — it exists purely so old data and in-flight API calls keep working unchanged. |

## 2. Capabilities

Most ordinary work in this app — creating farmers, quotations,
purchases, stock entries, and so on — is gated only by *tenant*
isolation (which business), not by role, exactly as it was before this
role system existed. A deliberately small, non-exhaustive set of
actions is additionally gated by a **capability**:

| Capability | Gates |
|---|---|
| `manage_staff` | Inviting/adding/removing staff, changing a membership's role |
| `manage_settings` | `Settings`, `QuotationSettings`, logo, manufacturing-company config, manufacturer/district authorisation (see `MANUFACTURER_AND_GST_CONFIGURATION.md`) |
| `view_audit_log` | Reading the audit log |
| `void_documents` | Reserved for future use (cancelling a posted invoice/purchase) |

Default capability-per-role (`ROLE_CAPABILITIES`):

| Role | manage_staff | manage_settings | view_audit_log | void_documents |
|---|:---:|:---:|:---:|:---:|
| owner | ✓ (always, unconditional) | ✓ | ✓ | ✓ |
| manager | ✓ | ✓ | ✓ | |
| accountant | | | ✓ | |
| sales_executive / storekeeper / data_entry_operator / operator | | | | |

A membership can additionally carry `permissions_overrides` — a
nullable JSON string `{"grant": [...], "revoke": [...]}` — layered on
top of the role default by `effective_capabilities()`. This is the
escape hatch for "this one accountant should also be able to manage
settings" without inventing a whole new role; it is never checked for
`owner`, which always passes regardless of what any override says.

`require_permission(capability)` (`app/services/permissions.py`) is the
FastAPI dependency every gated endpoint takes in place of plain
`get_active_business` — it resolves the business exactly the same way,
then 403s if the caller's effective capabilities don't include the one
named.

## 3. Getting staff into a business

Three distinct ways, each for a different situation:

- **`POST /{business_id}/staff/new`** — create a brand-new login *and*
  its membership together, in one step, for someone who doesn't already
  have an account on this app at all. (This replaced an old, removed,
  global `POST /auth/users` that had two real bugs: it let any owner
  list every business's staff system-wide, and deactivating an account
  through it locked someone out of every business they belonged to, not
  just the one being managed — see `TEST_REPORT.md` §9 for the detail.)
- **`POST /{business_id}/staff`** — link an *already-existing* account
  (by username) to this business with a given role, for someone who
  already uses this app elsewhere (e.g. for another business).
- **`POST /{business_id}/invitations`** → the invited person redeems it
  themselves via **`POST /join`** (`{business_id, code}`) from their own
  "Join a Business" screen, whether they already have an account or
  sign up fresh first. Invitations have an expiry and can be revoked
  (`DELETE /{business_id}/invitations/{id}`) before they're redeemed;
  a revoked or expired code can never be redeemed.

Every one of these — and every role change or activate/deactivate via
**`PUT /{business_id}/members/{membership_id}`** — is `manage_staff`-
gated and writes an `AuditLog` row (`app/services/audit.py`).

## 4. Deactivating staff vs. deactivating an account

`PUT /{business_id}/members/{membership_id}` with `is_active: false`
deactivates **one membership** — the person loses access to *this*
business only. It never touches the global `User.is_active` flag, so
the same person keeps using any other business they belong to without
interruption. Two things are always refused, regardless of capability:

- Nobody can change their own role or deactivate themselves here (an
  owner stuck without staff-management rights, or a manager who locks
  themselves out, would have no recovery path short of another owner) —
  have a different active owner/manager do it instead.
- The **last active owner** of a business can't be demoted or
  deactivated — a business can never end up with zero owners able to
  manage it.

## 5. Cross-business isolation

A capability check only ever answers "can this role do X *in the
business the request already resolved to*" — it is never itself the
thing that stops one business from reaching another's data. That's
`get_active_business`'s own re-verification against the caller's real
memberships (see `MULTI_BUSINESS_GUIDE.md` §3), checked by a dedicated
test suite (`backend/tests/test_cross_business_isolation.py`) precisely
because a capability system is easy to get right in isolation and wrong
the moment two businesses are involved — an account's `manage_staff` in
Business A must never let it touch Business B's staff, and a URL path
business_id must always be re-checked against the header-resolved
active business (`require_matching_business`), never trusted alone.

## 6. The audit log

Every staff/role/settings/authorisation change above writes one
`AuditLog` row (`business_id`, `user_id`, `action`, `detail`,
`occurred_at`) — a plain, append-only trail, readable via
`GET /{business_id}/audit-log` by anyone with `view_audit_log`. It
records *what* changed and *who* changed it, not a full before/after
diff; it exists for "did someone touch this GST registration recently"
accountability, not as a general change-history/undo mechanism.

## 7. Super-admin: one level above every business

`User.is_superadmin` is a separate, app-wide flag — never a
`BusinessMembership` role, never settable through any API, and checked
by its own dependency (`require_superadmin`,
`app/services/permissions.py`) that doesn't resolve an active business
at all. It exists for exactly one thing today: reviewing the
manufacturer-request queue (`MANUFACTURER_AND_GST_CONFIGURATION.md`
§1a) — a genuinely cross-business concern, since one reviewer needs to
see every business's requests in one place, which no per-business role
could do without itself becoming a cross-business leak.

The seeded `admin` account holds this flag by default
(`app/seed.py` — set every startup, not just on a fresh install, so an
upgraded database gets a reviewer too). Granting it to anyone else is a
direct database edit, deliberately: there is no "make this account a
super-admin" button anywhere in the app, the same way there's no API
that lets an account grant itself extra business roles.
