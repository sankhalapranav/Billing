from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantBase


class Voucher(TenantBase):
    """A cash/bank receipt or payment not tied to a specific Invoice or
    Purchase -- a farmer's advance before any quotation exists, a shop
    expense, a loan repayment, etc. The reference app's own Receipts &
    Vouchers register; Cash Voucher (the quick-entry screen) is just
    this same table filtered/created with payment_mode="Cash"."""

    __tablename__ = "vouchers"
    # See models/billing.py Quotation's own __table_args__ comment --
    # same fix: voucher_number unique per business, not globally.
    __table_args__ = (UniqueConstraint("business_id", "voucher_number", name="uq_vouchers_business_number"),)

    voucher_number: Mapped[str] = mapped_column(String)
    voucher_type: Mapped[str] = mapped_column(String)  # receipt | payment
    date: Mapped[str] = mapped_column(String)
    party_type: Mapped[str] = mapped_column(String, default="other")  # farmer | supplier | company | other
    party_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    party_name: Mapped[str] = mapped_column(String)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    payment_mode: Mapped[str] = mapped_column(String, default="Cash")
    reference_no: Mapped[str | None] = mapped_column(String, nullable=True)
    narration: Mapped[str | None] = mapped_column(String, nullable=True)
