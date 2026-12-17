import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditLog, Business, BusinessInvitation, BusinessMembership, User
from app.schemas import (
    AddStaffIn,
    AuditLogOut,
    BusinessMemberOut,
    BusinessOut,
    BusinessRegisterIn,
    InviteCreateIn,
    InviteOut,
    JoinBusinessIn,
    MembershipUpdateIn,
    MyBusinessOut,
    UserCreateIn,
)
from app.services.audit import log_action
from app.services.auth import hash_password
from app.services.permissions import CAPABILITIES, compute_overrides, effective_capabilities, require_permission, validate_role
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/businesses", tags=["businesses"])

# A-Z0-9 minus visually ambiguous characters (0/O, 1/I/L) -- these codes
# are meant to be read off a phone screen and typed on another device,
# not just copy-pasted.
_INVITE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _current_user(request: Request) -> User:
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


def _other_active_owner_exists(db: Session, business_id: int, excluding_membership_id: int) -> bool:
    return (
        db.query(BusinessMembership)
        .filter(
            BusinessMembership.business_id == business_id,
            BusinessMembership.role == "owner",
            BusinessMembership.is_active == True,  # noqa: E712
            BusinessMembership.id != excluding_membership_id,
        )
        .first()
        is not None
    )


@router.post("", response_model=BusinessOut)
def register_business(payload: BusinessRegisterIn, user: User = Depends(_current_user), db: Session = Depends(get_db)):
    """Brief §2.1. Transactional (one flush, one commit): a business is
    never left half-created with no owner able to reach it, and retrying
    this same call after a dropped connection can't silently create two
    businesses for one registration (see app/main.py's idempotency
    middleware, which this inherits like every other POST)."""
    business = Business(
        name=payload.name,
        owner_name=payload.owner_name,
        mobile=payload.mobile,
        email=payload.email,
        address=payload.address,
        state=payload.state,
        district=payload.district,
        taluka=payload.taluka,
        village=payload.village,
        pin_code=payload.pin_code,
        gstin=payload.gstin,
        pan=payload.pan,
        business_type=payload.business_type,
        preferred_language=payload.preferred_language,
    )
    db.add(business)
    db.flush()
    db.add(BusinessMembership(business_id=business.id, user_id=user.id, role="owner", is_active=True))

    # A new business starts with nothing to configure manually -- the
    # same generic, empty-identity Settings/QuotationSettings/
    # SchemeSettings rows _seed_* creates for the very first business at
    # app startup, just created now instead, scoped to this one. Never
    # copies another business's own values (brief §2.1's own rule).
    from app.models import QuotationSettings, Scheme, SchemeSettings, Settings
    from app.services.ledger import current_financial_year

    db.add(Settings(business_id=business.id, shop_name=payload.name, mobile=payload.mobile, address=payload.address, gstin=payload.gstin))
    db.add(QuotationSettings(business_id=business.id, default_cgst_pct=2.5, default_sgst_pct=2.5, default_file_expense_paise=0))
    for scheme in db.query(Scheme).all():
        db.add(
            SchemeSettings(
                business_id=business.id,
                scheme_id=scheme.id,
                hsn_no="8424",
                financial_year=current_financial_year(),
                cgst_pct=2.5,
                sgst_pct=2.5,
            )
        )

    log_action(db, business.id, user.id, "business.registered", business.name)
    db.commit()

    # Product catalog + required-document types -- its own independent
    # copy of the same generic defaults the very first business got at
    # app startup, not a reference to another business's rows (see
    # app/seed.py::seed_business_defaults).
    from app.seed import seed_business_defaults

    seed_business_defaults(db, business.id)

    db.refresh(business)
    return business


@router.get("/mine", response_model=list[MyBusinessOut])
def my_businesses(user: User = Depends(_current_user), db: Session = Depends(get_db)):
    """Brief §2.3 -- every business this account can switch into. The
    frontend's Business Switcher is built entirely off this list; a
    business not returned here is one the current account can never
    reach, whatever id it guesses (enforced again, independently, by
    get_active_business on every tenant-scoped request)."""
    rows = (
        db.query(BusinessMembership, Business)
        .join(Business, Business.id == BusinessMembership.business_id)
        .filter(BusinessMembership.user_id == user.id, BusinessMembership.is_active == True)  # noqa: E712
        .order_by(BusinessMembership.id)
        .all()
    )
    return [MyBusinessOut.model_validate({**BusinessOut.model_validate(b).model_dump(), "role": m.role}) for m, b in rows]


@router.get("/active", response_model=MyBusinessOut)
def active_business(
    request: Request,
    business: Business = Depends(get_active_business),
):
    """What X-Business-Id (or its absence) actually resolved to -- lets
    the frontend confirm its own guess of "which business is active"
    against the one piece of truth that matters, the backend's own
    membership check, right after login or a page reload."""
    return MyBusinessOut.model_validate({**BusinessOut.model_validate(business).model_dump(), "role": request.state.business_role})


def _require_matching_business(business_id: int, business: Business) -> None:
    # Every endpoint below takes business_id in the URL *and* resolves
    # the active business independently from X-Business-Id -- they must
    # agree, or a caller could put one business's id in the path while
    # actually authenticated against another. Never trust the path alone
    # (brief §3.2's "do not trust client-supplied business IDs").
    if business.id != business_id:
        raise HTTPException(403, "You are not a member of this business")


def _member_out(membership: BusinessMembership, user: User) -> BusinessMemberOut:
    return BusinessMemberOut(
        id=membership.id,
        user_id=user.id,
        username=user.username,
        name=user.name,
        role=membership.role,
        is_active=membership.is_active,
        capabilities=sorted(effective_capabilities(membership.role, membership.permissions_overrides)),
    )


@router.get("/{business_id}/members", response_model=list[BusinessMemberOut])
def list_members(business_id: int, business: Business = Depends(get_active_business), db: Session = Depends(get_db)):
    _require_matching_business(business_id, business)
    rows = (
        db.query(BusinessMembership, User)
        .join(User, User.id == BusinessMembership.user_id)
        .filter(BusinessMembership.business_id == business_id)
        .order_by(BusinessMembership.id)
        .all()
    )
    return [_member_out(m, u) for m, u in rows]


@router.put("/{business_id}/members/{membership_id}", response_model=BusinessMemberOut)
def update_member(
    business_id: int,
    membership_id: int,
    payload: MembershipUpdateIn,
    request: Request,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_staff")),
):
    """Role changes and activate/deactivate for an EXISTING membership --
    the one place both happen, so there's one audit trail entry per
    change rather than three different endpoints each writing their own.
    Deactivating someone here only ever removes their access to THIS
    business (their BusinessMembership row); it never touches their
    account or their membership in any other business they might also
    belong to (see auth.py's own businesses-scoped Users screen, which
    used to get this wrong by acting on the global User row)."""
    _require_matching_business(business_id, business)
    membership = db.get(BusinessMembership, membership_id)
    if not membership or membership.business_id != business_id:
        raise HTTPException(404, "Membership not found")

    caller = _current_user(request)
    if membership.user_id == caller.id and (payload.role is not None or payload.is_active is False or payload.capabilities is not None):
        raise HTTPException(400, "You can't change your own role or permissions here -- have another owner do it")

    if payload.role is not None:
        validate_role(payload.role)
        if membership.role == "owner" and payload.role != "owner" and not _other_active_owner_exists(db, business_id, membership.id):
            raise HTTPException(400, "Can't change the last active owner's role -- that would lock everyone out")
        membership.role = payload.role
        log_action(db, business_id, caller.id, "staff.role_changed", f"user_id={membership.user_id} -> {payload.role}")

    if payload.is_active is not None:
        if membership.is_active and not payload.is_active and membership.role == "owner" and not _other_active_owner_exists(db, business_id, membership.id):
            raise HTTPException(400, "Can't deactivate the last active owner -- that would lock everyone out")
        membership.is_active = payload.is_active
        log_action(
            db, business_id, caller.id,
            "staff.activated" if payload.is_active else "staff.deactivated",
            f"user_id={membership.user_id}",
        )

    if payload.capabilities is not None:
        unknown = set(payload.capabilities) - CAPABILITIES
        if unknown:
            raise HTTPException(400, f"Unknown capabilities: {', '.join(sorted(unknown))}")
        # Diffed against membership.role AS JUST UPDATED ABOVE, not the
        # old one -- see MembershipUpdateIn's own docstring for why that
        # order matters when both fields are sent together.
        membership.permissions_overrides = compute_overrides(membership.role, set(payload.capabilities))
        log_action(db, business_id, caller.id, "staff.permissions_changed", f"user_id={membership.user_id} -> {sorted(payload.capabilities)}")

    db.commit()
    db.refresh(membership)
    user = db.get(User, membership.user_id)
    return _member_out(membership, user)


@router.post("/{business_id}/staff", response_model=BusinessMemberOut)
def add_staff(
    business_id: int,
    payload: AddStaffIn,
    request: Request,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_staff")),
):
    """Brief §2.2 -- never creates a new business, and never a new User
    either: links an EXISTING account into this one by username."""
    _require_matching_business(business_id, business)
    validate_role(payload.role)

    user = db.query(User).filter(User.username == payload.username).first()
    if not user:
        raise HTTPException(404, f"No user account named {payload.username!r} -- they need to register one first")

    existing = (
        db.query(BusinessMembership)
        .filter(BusinessMembership.business_id == business_id, BusinessMembership.user_id == user.id)
        .first()
    )
    caller = _current_user(request)
    if existing:
        existing.role = payload.role
        existing.is_active = True
        membership = existing
    else:
        membership = BusinessMembership(business_id=business_id, user_id=user.id, role=payload.role, is_active=True)
        db.add(membership)
    log_action(db, business_id, caller.id, "staff.added", f"username={payload.username} role={payload.role}")
    db.commit()
    db.refresh(membership)

    return _member_out(membership, user)


@router.post("/{business_id}/staff/new", response_model=BusinessMemberOut)
def add_new_staff(
    business_id: int,
    payload: UserCreateIn,
    request: Request,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_staff")),
):
    """Creates a brand new account AND its BusinessMembership in this
    business together, in one step -- for staff who don't already have
    their own login (the convenience the old, global POST /auth/users
    used to offer, minus the bug where it never created a membership at
    all). For someone who'll create their own account themselves,
    POST .../invitations is the better fit; for an account that already
    exists, use add_staff above."""
    _require_matching_business(business_id, business)
    validate_role(payload.role)
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(400, "That username is already taken")
    if len(payload.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")

    user = User(username=payload.username, name=payload.name, password_hash=hash_password(payload.password), role="operator")
    db.add(user)
    db.flush()
    membership = BusinessMembership(business_id=business_id, user_id=user.id, role=payload.role, is_active=True)
    db.add(membership)
    log_action(db, business_id, _current_user(request).id, "staff.created", f"username={payload.username} role={payload.role}")
    db.commit()
    db.refresh(membership)
    return _member_out(membership, user)


def _generate_invite_code() -> str:
    return "".join(secrets.choice(_INVITE_ALPHABET) for _ in range(8))


@router.post("/{business_id}/invitations", response_model=InviteOut)
def create_invitation(
    business_id: int,
    payload: InviteCreateIn,
    request: Request,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_staff")),
):
    """Brief §3.1's real invitation flow: generates a short code for
    someone who ISN'T onboarded yet at all (no username to hand
    add_staff) -- they redeem it themselves via POST /join. A code is
    regenerated (collision retried, not just hoped away) until it's
    actually unique across every business, since codes are the only
    thing that proves who's allowed to redeem one."""
    _require_matching_business(business_id, business)
    validate_role(payload.role)
    if payload.expires_in_hours <= 0 or payload.expires_in_hours > 24 * 30:
        raise HTTPException(400, "expires_in_hours must be between 1 and 720 (30 days)")

    caller = _current_user(request)
    for _attempt in range(10):
        code = _generate_invite_code()
        if not db.query(BusinessInvitation).filter(BusinessInvitation.code == code).first():
            break
    else:
        raise HTTPException(500, "Could not generate a unique invite code -- try again")

    invite = BusinessInvitation(
        business_id=business_id,
        code=code,
        role=payload.role,
        created_by_user_id=caller.id,
        expires_at=datetime.utcnow() + timedelta(hours=payload.expires_in_hours),
    )
    db.add(invite)
    log_action(db, business_id, caller.id, "invitation.created", f"role={payload.role}")
    db.commit()
    db.refresh(invite)
    return invite


@router.get("/{business_id}/invitations", response_model=list[InviteOut])
def list_invitations(
    business_id: int,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_staff")),
):
    _require_matching_business(business_id, business)
    return (
        db.query(BusinessInvitation)
        .filter(BusinessInvitation.business_id == business_id)
        .order_by(BusinessInvitation.id.desc())
        .all()
    )


@router.delete("/{business_id}/invitations/{invitation_id}")
def revoke_invitation(
    business_id: int,
    invitation_id: int,
    request: Request,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_staff")),
):
    _require_matching_business(business_id, business)
    invite = db.get(BusinessInvitation, invitation_id)
    if not invite or invite.business_id != business_id:
        raise HTTPException(404, "Invitation not found")
    invite.is_revoked = True
    log_action(db, business_id, _current_user(request).id, "invitation.revoked", invite.code)
    db.commit()
    return {"ok": True}


@router.post("/join", response_model=BusinessMemberOut)
def join_business(payload: JoinBusinessIn, user: User = Depends(_current_user), db: Session = Depends(get_db)):
    """The self-service redemption half of create_invitation -- any
    logged-in account (new or existing) with a real, live code for this
    business id can join it at the role that code carries. Deliberately
    the ONLY way an account can join a business it wasn't already a
    member of without an owner/manager directly adding its username
    (brief §3.2's "prevent unrestricted public staff registration" --
    nothing here lets a stranger onto a business without a code someone
    on the inside actually generated for them)."""
    invite = (
        db.query(BusinessInvitation)
        .filter(BusinessInvitation.business_id == payload.business_id, BusinessInvitation.code == payload.code.strip().upper())
        .first()
    )
    if not invite or invite.is_revoked or invite.redeemed_by_user_id is not None:
        raise HTTPException(400, "That invite code isn't valid. Check it and try again.")
    if invite.expires_at < datetime.utcnow():
        raise HTTPException(400, "That invite code has expired -- ask for a new one.")

    existing = (
        db.query(BusinessMembership)
        .filter(BusinessMembership.business_id == invite.business_id, BusinessMembership.user_id == user.id)
        .first()
    )
    if existing:
        existing.role = invite.role
        existing.is_active = True
        membership = existing
    else:
        membership = BusinessMembership(business_id=invite.business_id, user_id=user.id, role=invite.role, is_active=True)
        db.add(membership)

    invite.redeemed_by_user_id = user.id
    invite.redeemed_at = datetime.utcnow()
    log_action(db, invite.business_id, user.id, "invitation.redeemed", f"role={invite.role}")
    db.commit()
    db.refresh(membership)
    return _member_out(membership, user)


@router.get("/{business_id}/audit-log", response_model=list[AuditLogOut])
def get_audit_log(
    business_id: int,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("view_audit_log")),
):
    _require_matching_business(business_id, business)
    rows = (
        db.query(AuditLog, User)
        .outerjoin(User, User.id == AuditLog.user_id)
        .filter(AuditLog.business_id == business_id)
        .order_by(AuditLog.id.desc())
        .limit(500)
        .all()
    )
    return [
        AuditLogOut(
            id=log.id, user_id=log.user_id, user_name=user.name if user else None,
            action=log.action, detail=log.detail, occurred_at=log.occurred_at,
        )
        for log, user in rows
    ]
