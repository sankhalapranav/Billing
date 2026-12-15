from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, BusinessMembership, User
from app.schemas import AddStaffIn, BusinessMemberOut, BusinessOut, BusinessRegisterIn, MyBusinessOut
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/businesses", tags=["businesses"])


def _current_user(request: Request) -> User:
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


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


@router.get("/{business_id}/members", response_model=list[BusinessMemberOut])
def list_members(business_id: int, business: Business = Depends(get_active_business), db: Session = Depends(get_db)):
    if business.id != business_id:
        raise HTTPException(403, "You are not a member of this business")
    rows = (
        db.query(BusinessMembership, User)
        .join(User, User.id == BusinessMembership.user_id)
        .filter(BusinessMembership.business_id == business_id)
        .order_by(BusinessMembership.id)
        .all()
    )
    return [
        BusinessMemberOut(id=m.id, user_id=u.id, username=u.username, name=u.name, role=m.role, is_active=m.is_active)
        for m, u in rows
    ]


@router.post("/{business_id}/staff", response_model=BusinessMemberOut)
def add_staff(
    business_id: int,
    payload: AddStaffIn,
    request: Request,
    business: Business = Depends(get_active_business),
    db: Session = Depends(get_db),
):
    """Brief §2.2 -- never creates a new business, and never a new User
    either: links an EXISTING account into this one by username. Owner-
    only, same reasoning as auth.py's require_owner (an operator account
    granting itself or a friend access to a business it doesn't own
    would defeat the entire point of tenant isolation)."""
    if business.id != business_id:
        raise HTTPException(403, "You are not a member of this business")
    if request.state.business_role != "owner":
        raise HTTPException(403, "Only this business's owner can add staff")

    user = db.query(User).filter(User.username == payload.username).first()
    if not user:
        raise HTTPException(404, f"No user account named {payload.username!r} -- they need to register one first")

    existing = (
        db.query(BusinessMembership)
        .filter(BusinessMembership.business_id == business_id, BusinessMembership.user_id == user.id)
        .first()
    )
    if existing:
        existing.role = payload.role
        existing.is_active = True
        db.commit()
        membership = existing
    else:
        membership = BusinessMembership(business_id=business_id, user_id=user.id, role=payload.role, is_active=True)
        db.add(membership)
        db.commit()
        db.refresh(membership)

    return BusinessMemberOut(id=membership.id, user_id=user.id, username=user.username, name=user.name, role=membership.role, is_active=membership.is_active)
