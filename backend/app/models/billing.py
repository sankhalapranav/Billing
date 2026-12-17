from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class Quotation(TenantBase):
    __tablename__ = "quotations"
    # Was unique=True on quotation_number alone -- a single shared
    # sequence across EVERY business using the same (very commonly
    # left at its default) prefix, since app/services/numbering.py's
    # next_quotation_number counted ALL businesses' rows with no
    # business_id filter of its own. That leaked one business's own
    # document volume to any other watching its own numbers jump by
    # more than one between creates, and gave a brand new business's
    # very first quotation some arbitrary continuing number instead of
    # 0001. Composite with business_id instead: each business's own
    # numbering is now genuinely its own, never shared with anyone
    # else's, and the DB itself (not just app logic) still refuses a
    # real duplicate within one business.
    __table_args__ = (UniqueConstraint("business_id", "quotation_number", name="uq_quotations_business_number"),)

    scheme_file_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_files.id"), nullable=True)
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id"), nullable=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    quotation_number: Mapped[str] = mapped_column(String)
    date: Mapped[str] = mapped_column(String)
    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    spacing_label: Mapped[str | None] = mapped_column(String, nullable=True)
    irrigation_set_type: Mapped[str | None] = mapped_column(String, nullable=True)
    # Set on a Quick Quotation (no scheme file / land parcel exists yet to
    # read an area from) so the printed paper still has a real area to
    # show, instead of a blank dash. This is the proposed DRIP irrigation
    # area, not the farmer's total landholding (see land_area_ha below) --
    # the 12mm/16mm lateral-size rule is deliberately based on this one.
    area_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    # The land location + total land area, captured at quotation intake
    # time (before any LandParcel/SchemeFile exists) so a standalone
    # quotation can still carry a real Gat/survey number and village --
    # convert-to-filing finds-or-creates the matching LandParcel from
    # these fields rather than asking for them a second time.
    land_district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True)
    land_taluka_id: Mapped[int | None] = mapped_column(ForeignKey("talukas.id"), nullable=True)
    land_village_id: Mapped[int | None] = mapped_column(ForeignKey("villages.id"), nullable=True)
    survey_gat_no: Mapped[str | None] = mapped_column(String, nullable=True)
    land_area_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 12mm/16mm, fixed at intake and carried onto the SchemeFile once
    # converted -- see app/services/lateral_rule.py for the >=2ha-forces-
    # 16mm business rule (based on area_ha, the drip area, above).
    lateral_size: Mapped[str | None] = mapped_column(String, nullable=True)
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
    # Which brand this quotation is being written for -- drives the
    # printed "AUTHORIZED DEALER" badge (see print_templates.py). Settable
    # directly on a standalone quotation (not only inherited from a scheme
    # file's own manufacturing_company_id, which doesn't exist until a
    # filing does), and carried onto the Invoice on convert-to-invoice.
    manufacturing_company_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_companies.id"), nullable=True)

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
    # Free text, same as on BoqItem/DeliveryChallanItem -- not every item
    # has one in practice, and this is never validated against a real CML
    # list.
    cml_no: Mapped[str | None] = mapped_column(String, nullable=True)
    # "fixed_cost" (the drip system's own main components -- pipe,
    # lateral, filter, emitters) or "pvc_fittings" (joiners/elbows/tees/
    # grommets/...), the same split BoqItem already uses for its own
    # printed papers. Drives both the printed Quotation's two subtotalled
    # sections and which items are even eligible for a batch number at
    # all (see batch_categories.py) -- a shop doesn't track a batch
    # number per elbow, only per main component.
    section: Mapped[str] = mapped_column(String, default="fixed_cost")

    quotation: Mapped[Quotation] = relationship(back_populates="items")


class Invoice(TenantBase):
    __tablename__ = "invoices"
    # See Quotation's own __table_args__ comment above -- same fix, same
    # reason: invoice_number must be unique per business, not globally.
    __table_args__ = (UniqueConstraint("business_id", "invoice_number", name="uq_invoices_business_number"),)

    quotation_id: Mapped[int | None] = mapped_column(ForeignKey("quotations.id"), nullable=True)
    scheme_file_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_files.id"), nullable=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    # Copied from Quotation.manufacturing_company_id on convert-to-invoice --
    # drives the printed "AUTHORIZED DEALER" badge the same way as on the
    # Quotation (see print_templates.py).
    manufacturing_company_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_companies.id"), nullable=True)
    invoice_number: Mapped[str] = mapped_column(String)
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
    # Picked at Tax Invoice time, never copied from QuotationItem -- a
    # quotation stays batch-free (it's drafted before any real stock is
    # allocated against it), so this is the first point in the workflow
    # a batch number can honestly exist on a line.
    batch_no: Mapped[str | None] = mapped_column(String, nullable=True)
    # Copied from QuotationItem on convert-to-invoice (see
    # quotations.py::convert_to_invoice), both freely editable after.
    cml_no: Mapped[str | None] = mapped_column(String, nullable=True)
    section: Mapped[str] = mapped_column(String, default="fixed_cost")

    invoice: Mapped[Invoice] = relationship(back_populates="items")


class CashSale(TenantBase):
    """A walk-in, pay-now-take-now bill for miscellaneous products --
    separate from Quotation/Invoice because it has no farmer, no scheme
    file, and nothing owed afterwards (paid in full at the counter).
    Customer details are a plain optional label, never a Farmer record."""

    __tablename__ = "cash_sales"
    # See Quotation's own __table_args__ comment above -- same fix.
    __table_args__ = (UniqueConstraint("business_id", "bill_number", name="uq_cash_sales_business_number"),)

    bill_number: Mapped[str] = mapped_column(String)
    date: Mapped[str] = mapped_column(String)
    customer_name: Mapped[str | None] = mapped_column(String, nullable=True)
    customer_mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    # Same District/Taluka/Village master every other part of the app
    # reuses (models/core.py) -- never a free-text duplicate, per the
    # brief's own "no duplicate village records" rule. Resolved to a
    # name in CashSaleOut the same way farmers.py's own /directory
    # endpoint resolves Farmer.village_id, not stored redundantly here.
    village_id: Mapped[int | None] = mapped_column(ForeignKey("villages.id"), nullable=True)
    payment_mode: Mapped[str] = mapped_column(String, default="Cash")
    # A bill created before this flag existed has rate_paise that was
    # always EXCLUSIVE of GST, with cgst_paise/sgst_paise added on top
    # of subtotal_paise -- that calculation (create_cash_sale's old
    # path) is preserved byte-for-byte for every such row, forever.
    # Only a bill with gst_inclusive=True uses the new formula (item
    # rate already includes GST; subtotal_paise is simply the sum of
    # those inclusive amounts, taxable_value_paise/cgst_paise/sgst_paise/
    # igst_paise are backed OUT of it, and total_paise == subtotal_paise
    # since nothing is added on top). Never reinterpret an old row by
    # flipping this flag after the fact.
    gst_inclusive: Mapped[bool] = mapped_column(Boolean, default=False)
    # A per-bill choice, not an automatic one -- this codebase has no
    # existing notion of "business's own state" vs "customer's state"
    # to detect inter-state from (confirmed: no such field anywhere in
    # Settings/Business), so IGST is applied only when the counter
    # clerk actually ticks it for a specific bill, same as a GSTIN-
    # holding customer would be identified by hand today.
    is_interstate: Mapped[bool] = mapped_column(Boolean, default=False)
    cgst_pct: Mapped[float] = mapped_column(Float, default=0.0)
    sgst_pct: Mapped[float] = mapped_column(Float, default=0.0)
    igst_pct: Mapped[float] = mapped_column(Float, default=0.0)
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0)
    # The pre-GST base a gst_inclusive bill's cgst/sgst/igst were backed
    # out of -- 0 and unused on an old exclusive bill, where
    # subtotal_paise already *is* the taxable base.
    taxable_value_paise: Mapped[int] = mapped_column(Integer, default=0)
    cgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    sgst_paise: Mapped[int] = mapped_column(Integer, default=0)
    igst_paise: Mapped[int] = mapped_column(Integer, default=0)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list["CashSaleItem"]] = relationship(
        back_populates="cash_sale", cascade="all, delete-orphan", order_by="CashSaleItem.sort_order"
    )


class CashSaleItem(TimestampedBase):
    __tablename__ = "cash_sale_items"

    cash_sale_id: Mapped[int] = mapped_column(ForeignKey("cash_sales.id"))
    # Null for a one-off typed line (e.g. a service charge or a product
    # not worth catalogu-ing) -- present for a line picked from Products,
    # which is also the only kind that moves stock (see
    # stock_engine.post_cash_sale_stock_out).
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    # Exclusive-of-GST on an old (gst_inclusive=False) bill, same as
    # always; inclusive-of-GST on a new one -- see CashSale.
    # gst_inclusive's own comment. Never reinterpreted after the fact.
    rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    # Per-item GST rate -- genuinely new (neither QuotationItem nor
    # InvoiceItem has one; both still use one flat bill-level cgst_pct/
    # sgst_pct). 0.0 on every pre-existing row, which is correct: an
    # old item's GST was never computed from this field at all, only
    # from the bill-level rate, so backfilling 0 here changes nothing
    # about how that row is read. Defaults to Product.gst_pct when a
    # line is picked from Products; a free-typed line requires the
    # counter clerk to pick one explicitly (brief: "custom items
    # require an applicable GST selection").
    gst_pct: Mapped[float] = mapped_column(Float, default=0.0)
    # Per-item breakdown, stored (not recomputed later) so a reopened
    # bill shows exactly what was charged even if Product.gst_pct
    # changes afterwards -- same "snapshot, don't recompute" principle
    # as gst_inclusive above. Both 0 on an old exclusive-rate item.
    taxable_value_paise: Mapped[int] = mapped_column(Integer, default=0)
    gst_paise: Mapped[int] = mapped_column(Integer, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    cash_sale: Mapped[CashSale] = relationship(back_populates="items")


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
