from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Business(TimestampedBase):
    """One independent dealer/shop using this ERP. Everything a business
    owns (farmers, quotations, stock, ...) hangs off this via
    TenantBase.business_id -- see MULTI_BUSINESS_GUIDE.md.

    Deliberately holds only registration/identity fields (brief §2.1) --
    the operational config that already existed before multi-business
    (logo, GST defaults, document-number prefixes, bank details) stays
    on Settings, which becomes a one-row-per-business table instead of a
    singleton rather than duplicating those columns here."""

    __tablename__ = "businesses"

    name: Mapped[str] = mapped_column(String)
    owner_name: Mapped[str | None] = mapped_column(String, nullable=True)
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, default="Maharashtra")
    district: Mapped[str | None] = mapped_column(String, nullable=True)
    taluka: Mapped[str | None] = mapped_column(String, nullable=True)
    village: Mapped[str | None] = mapped_column(String, nullable=True)
    pin_code: Mapped[str | None] = mapped_column(String, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String, nullable=True)
    pan: Mapped[str | None] = mapped_column(String, nullable=True)
    business_type: Mapped[str | None] = mapped_column(String, nullable=True)
    preferred_language: Mapped[str] = mapped_column(String, default="mr")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    memberships: Mapped[list["BusinessMembership"]] = relationship(back_populates="business")


class BusinessMembership(TimestampedBase):
    """Which users can act within which business, and as what role --
    the thing that makes "add staff to an existing business" (brief
    §2.2) different from "register a new business" (§2.1): the former
    only ever creates a row here, never a new Business. A user with more
    than one active row here belongs to more than one business (§2.3)
    and picks which one is active per request via the X-Business-Id
    header (app/services/tenancy.py).

    Role is one of app.services.permissions.ROLES (owner, manager,
    accountant, sales_executive, storekeeper, data_entry_operator) --
    still a free-text column, not a DB enum, so adding a role later
    never needs a migration, but every write path validates it against
    that fixed list (see businesses.py's own _validate_role). What each
    role can do is a fixed default matrix in permissions.py, not stored
    per-row; permissions_overrides is the one per-membership escape
    hatch from that default, for the rare case a specific staff member
    genuinely needs one capability their role doesn't normally carry (or
    shouldn't have one it normally does) -- never a replacement for
    picking the right role."""

    __tablename__ = "business_memberships"
    __table_args__ = (UniqueConstraint("business_id", "user_id", name="uq_business_membership"),)

    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String, default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # JSON object {"grant": [...capability names...], "revoke": [...]},
    # applied on top of the role's own default capability set. Nullable
    # (not default "{}") so a plain membership with no overrides at all
    # -- the overwhelming majority -- costs nothing to read or reason
    # about; app.services.permissions treats null exactly like {}.
    permissions_overrides: Mapped[str | None] = mapped_column(String, nullable=True)

    business: Mapped[Business] = relationship(back_populates="memberships")
    user = relationship("User")


class BusinessInvitation(TimestampedBase):
    """A real invitation (brief §3.1's "staff invitations, acceptance and
    activation"), not an owner having to already know a username: the
    owner (or anyone with the manage_staff capability) generates a
    short-lived code for a specific role; anyone who has that code and
    this business's own id can redeem it (POST /api/businesses/join) to
    create their own BusinessMembership at that role -- whether they're
    an already-registered account or sign up fresh first. A code is
    single-use (redeemed_by_user_id set) and not reusable after
    expires_at, matching how a real invite link works everywhere else.
    Deliberately NOT how an owner adds an EXISTING, already-known
    username (that stays businesses.py's own add_staff, unchanged) --
    this is for the person who isn't onboarded yet at all."""

    __tablename__ = "business_invitations"

    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    code: Mapped[str] = mapped_column(String, unique=True, index=True)
    role: Mapped[str] = mapped_column(String, default="operator")
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    redeemed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    business: Mapped[Business] = relationship()
