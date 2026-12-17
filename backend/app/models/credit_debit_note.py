from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class CreditDebitNote(TenantBase):
    """A Credit Note (issued to a farmer, reducing what they owe on an
    Invoice -- a sales return or a billing correction) or a Debit Note
    (issued to a supplier against a Purchase -- a purchase return).
    A credit note's amount is actually applied to its Invoice's
    balance_paise, the same way Payment is (see record_payment in
    routers/invoices.py); a debit note's effect on what's owed to the
    supplier is read by the Company Account ledger (app/services/
    company_ledger.py), not duplicated here."""

    __tablename__ = "credit_debit_notes"
    # See models/billing.py Quotation's own __table_args__ comment --
    # same fix: note_number unique per business, not globally.
    __table_args__ = (UniqueConstraint("business_id", "note_number", name="uq_credit_debit_notes_business_number"),)

    note_type: Mapped[str] = mapped_column(String)  # credit | debit
    note_number: Mapped[str] = mapped_column(String)
    date: Mapped[str] = mapped_column(String)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"), nullable=True)
    purchase_id: Mapped[int | None] = mapped_column(ForeignKey("purchases.id"), nullable=True)
    party_name: Mapped[str] = mapped_column(String)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0)
    cgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    sgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list["CreditDebitNoteItem"]] = relationship(
        back_populates="note", cascade="all, delete-orphan"
    )
    invoice = relationship("Invoice")
    purchase = relationship("Purchase")


class CreditDebitNoteItem(TimestampedBase):
    __tablename__ = "credit_debit_note_items"

    note_id: Mapped[int] = mapped_column(ForeignKey("credit_debit_notes.id"))
    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)

    note: Mapped[CreditDebitNote] = relationship(back_populates="items")
