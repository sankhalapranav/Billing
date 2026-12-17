"""The role/permission model for brief §3 ("Multi-user and security").

A membership's role picks a fixed default set of capabilities from
ROLE_CAPABILITIES below; permissions_overrides (a JSON {"grant": [...],
"revoke": [...]} string on BusinessMembership) can add or remove
individual ones on top of that default for a specific staff member,
without needing a new role. Capabilities are coarse and workflow-shaped
(e.g. "manage_stock", not "edit_stock_movement_row") -- enough to gate
the handful of genuinely sensitive actions brief §3.2 calls out (owner-
level configuration, GST registration, staff management) without
pretending to be a full per-field ACL system.

OWNER always has every capability, unconditionally, regardless of
ROLE_CAPABILITIES or any override -- an owner locking themselves out of
their own business via a bad override would be a real, surprising
failure mode with no recovery path short of a second owner, so this is
enforced in code, not just by what the default table happens to list.
"""
from __future__ import annotations

import json

from fastapi import Depends, HTTPException, Request

from app.models import Business, BusinessMembership, User
from app.services.tenancy import get_active_business

# Kept in one place (not scattered string literals) so a new role is
# exactly one line here plus one line in ROLE_CAPABILITIES -- never a
# schema change, since BusinessMembership.role is a plain string.
ROLES = [
    "owner",
    "manager",
    "accountant",
    "sales_executive",
    "storekeeper",
    "data_entry_operator",
    # Every membership created before this phase (and every schema
    # default that predates it -- AddStaffIn, UserCreateIn,
    # InviteCreateIn) uses this generic role; kept valid rather than
    # migrated so existing data and in-flight API calls don't break.
    # Carries the same (empty) capability set as data_entry_operator.
    "operator",
]

# Every capability this app actually gates something behind today.
# Deliberately not exhaustive of every possible action -- see the
# module docstring; most ordinary CRUD (farmers, quotations, purchases,
# ...) stays open to any active member of the business, same as before
# Phase 3, and is gated only by tenant isolation (which business), not
# by role. Only the handful of genuinely sensitive actions brief §3.2
# names are gated here.
CAPABILITIES = {
    "manage_staff",       # invite/add/remove staff, change roles
    "manage_settings",    # Settings, QuotationSettings, SchemeSettings, GST registration, manufacturer config
    "view_audit_log",
    "void_documents",     # cancel/delete a posted invoice, purchase, etc. (reserved for future use)
}

ROLE_CAPABILITIES: dict[str, set[str]] = {
    "owner": set(CAPABILITIES),  # redundant with the hardcoded bypass below, but kept honest/explicit here too
    "manager": {"manage_staff", "manage_settings", "view_audit_log"},
    "accountant": {"view_audit_log"},
    "sales_executive": set(),
    "storekeeper": set(),
    "data_entry_operator": set(),
    "operator": set(),
}


def compute_overrides(role: str, desired_capabilities: set[str]) -> str | None:
    """Converts a full desired effective-capability set into the
    grant/revoke JSON permissions_overrides actually stores, diffed
    against the role's own default set -- the API/UI only ever has to
    reason about "which capabilities should this person have", never
    construct a grant/revoke pair by hand. Returns None (clearing any
    existing override) when the desired set exactly matches the role's
    own default, since there's nothing left to override at that point."""
    if role == "owner":
        # Owner always has every capability regardless of any override
        # (see this module's own docstring) -- storing one here would be
        # dead data that could never actually change anything.
        return None
    default = set(ROLE_CAPABILITIES.get(role, set()))
    grant = sorted(desired_capabilities - default)
    revoke = sorted(default - desired_capabilities)
    if not grant and not revoke:
        return None
    return json.dumps({"grant": grant, "revoke": revoke})


def _parse_overrides(raw: str | None) -> tuple[set[str], set[str]]:
    if not raw:
        return set(), set()
    try:
        data = json.loads(raw)
    except ValueError:
        return set(), set()
    grant = set(data.get("grant") or [])
    revoke = set(data.get("revoke") or [])
    return grant, revoke


def effective_capabilities(role: str, permissions_overrides: str | None) -> set[str]:
    if role == "owner":
        return set(CAPABILITIES)
    base = set(ROLE_CAPABILITIES.get(role, set()))
    grant, revoke = _parse_overrides(permissions_overrides)
    return (base | grant) - revoke


def has_capability(role: str, permissions_overrides: str | None, capability: str) -> bool:
    if role == "owner":
        return True
    return capability in effective_capabilities(role, permissions_overrides)


def require_permission(capability: str):
    """FastAPI dependency factory: `business: Business = Depends(require_permission("manage_settings"))`.
    Resolves the active business exactly like get_active_business (so it
    can be used as a drop-in replacement wherever a route currently
    takes `business: Business = Depends(get_active_business)`), and
    additionally 403s if the caller's role in that business doesn't
    carry the given capability."""

    def _dep(request: Request, business: Business = Depends(get_active_business)) -> Business:
        role = request.state.business_role
        membership = request.state.business_membership
        if not has_capability(role, membership.permissions_overrides, capability):
            raise HTTPException(403, f"Your role in this business doesn't allow this ({capability}).")
        return business

    return _dep


def validate_role(role: str) -> None:
    if role not in ROLES:
        raise HTTPException(400, f"Role must be one of: {', '.join(ROLES)}")


def require_superadmin(request: Request) -> User:
    """Gate for the manufacturer-request review queue
    (app/routers/manufacturer_requests.py) -- a cross-business concern,
    so deliberately NOT built on get_active_business/require_permission:
    a super-admin reviews every business's requests in one place, not
    "the active business"'s own, and needs no X-Business-Id at all.
    `request.state.user` is set by app/main.py's own session middleware
    before any route handler runs, same source `auth.py::current_user`
    reads -- read directly here rather than importing a router function
    into a service module."""
    user = request.state.user
    if not user or not user.is_superadmin:
        raise HTTPException(403, "Super-admin access required")
    return user


def require_matching_business(business_id: int, business: Business) -> None:
    """Every `/{business_id}/...` endpoint takes business_id in the URL
    *and* resolves the active business independently from X-Business-Id
    -- they must agree, or a caller could put one business's id in the
    path while actually authenticated against another. Never trust the
    path alone (brief §3.2's "do not trust client-supplied business
    IDs")."""
    if business.id != business_id:
        raise HTTPException(403, "You are not a member of this business")
