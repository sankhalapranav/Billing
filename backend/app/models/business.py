from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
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

    Role is still the same free-text column User.role already used
    (owner/operator today) rather than a new enum -- Phase 3 ("Multi-
    user and security") is where the brief's richer role list
    (Manager/Accountant/Storekeeper/...) and real permission checks
    land; this phase only needs "is this user allowed in this business
    at all, and are they its owner," which role already answers."""

    __tablename__ = "business_memberships"
    __table_args__ = (UniqueConstraint("business_id", "user_id", name="uq_business_membership"),)

    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String, default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    business: Mapped[Business] = relationship(back_populates="memberships")
    user = relationship("User")
