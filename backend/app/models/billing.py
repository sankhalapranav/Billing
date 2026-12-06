from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Quotation(TimestampedBase):
    __tablename__ = "quotations"

    scheme_file_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_files.id"), nullable=True)
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id"), nullable=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    quotation_number: Mapped[str] = mapped_column(String, unique=True)
    date: Mapped[str] = mapped_column(String)
    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    spacing_label: Mapped[str | None] = mapped_column(String, nullable=True)
    irrigation_set_type: Mapped[str | None] = mapped_column(String, nullable=True)
    # Set on a Quick Quotation (no scheme file / land parcel exists yet to
    # read an area from) so the printed paper still has a real area to
    # show, instead of a blank dash.
    area_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    cgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
    sgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
    subsidy_pct: Mapped[float] = mapped_column(Float, default=0.0)
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0)
    cgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    sgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    grand_total_paise: Mapped[int] = mapped_column(Integer, default=0)
    subsidy_paise: Mapped[int] = mapped_column(Integer, default=0)
    # The government's own cost ceiling for this spacing/area, when the
    # spacing matches one of the 15 categories in the POCRA/PMKSY circular
    # (app/services/subsidy_cost_limit.py) -- null when no ceiling applies
    # (an unrecognised/custom spacing, or none set yet), in which case
    # subsidy_capped is always False and subsidy_paise is uncapped.
    indicative_cost_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subsidy_capped: Mapped[bool] = mapped_column(Boolean, default=False)
    # A one-time paperwork/filing charge some shops pass on to the farmer,
    # on top of the material cost -- not GST-taxed, so it sits outside
    # subtotal/cgst/sgst and is added straight onto what the farmer owes.
    file_expense_paise: Mapped[int] = mapped_column(Integer, default=0)
    # What the farmer has actually paid toward this quotation so far --
    # tracked separately from farmer_payable_paise (what they owe), since
    # a quotation is often paid in more than one instalment.
    amount_deposited_paise: Mapped[int] = mapped_column(Integer, default=0)
    farmer_payable_paise: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="open")
    expires_at: Mapped[str | None] = mapped_column(String, nullable=True)

    items: Mapped[list["QuotationItem"]] = relationship(
        back_populates="quotation", cascade="all, delete-orphan", order_by="QuotationItem.sort_order"
    )
    farmer = relationship("Farmer")


class QuotationItem(TimestampedBase):
    __tablename__ = "quotation_items"

    quotation_id: Mapped[int] = mapped_column(ForeignKey("quotations.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    quotation: Mapped[Quotation] = relationship(back_populates="items")


class Invoice(TimestampedBase):
    __tablename__ = "invoices"

    quotation_id: Mapped[int | None] = mapped_column(ForeignKey("quotations.id"), nullable=True)
    scheme_file_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_files.id"), nullable=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    invoice_number: Mapped[str] = mapped_column(String, unique=True)
    date: Mapped[str] = mapped_column(String)
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0)
    cgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    sgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)
    paid_paise: Mapped[int] = mapped_column(Integer, default=0)
    balance_paise: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="unpaid")

    items: Mapped[list["InvoiceItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
    farmer = relationship("Farmer")


class InvoiceItem(TimestampedBase):
    __tablename__ = "invoice_items"

    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)

    invoice: Mapped[Invoice] = relationship(back_populates="items")


class Payment(TimestampedBase):
    """One instalment a farmer pays toward an invoice -- genuinely new.
    Invoice.paid_paise/balance_paise existed before this (set at
    creation, always 0/full) but nothing anywhere ever updated them
    after that: a real, confirmed dead pair of fields. This is the only
    place a Payment row is created, and the only place those two
    Invoice columns (plus status) are ever changed after creation --
    see app/routers/invoices.py::record_payment. Kept as its own table
    (date/amount per instalment) rather than just bumping Invoice.
    paid_paise directly, so a farmer's "last activity date" for the
    aging ledger (app/routers/farmers.py::farmer_ledger) can be the most
    recent payment, not the invoice's own (possibly much older) date.
    """

    __tablename__ = "payments"

    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    date: Mapped[str] = mapped_column(String)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    method: Mapped[str] = mapped_column(String, default="Cash")
    note: Mapped[str | None] = mapped_column(String, nullable=True)

    invoice: Mapped[Invoice] = relationship()
