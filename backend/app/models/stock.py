from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Supplier(TimestampedBase):
    __tablename__ = "suppliers"

    name: Mapped[str] = mapped_column(String)
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str | None] = mapped_column(String, nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String, nullable=True)


class SupplierScanTemplate(TimestampedBase):
    """The Qty/Rate/Amount column positions a Scan Bill parse last found
    for this supplier, as a fraction of the page width (resolution-
    independent, so it still applies to a bill scanned at a different
    size/zoom). One row per supplier, kept up to date with whatever
    parse most recently succeeded by finding the header itself.

    The real payoff is for a supplier whose invoices *don't* have a
    cleanly machine-findable header every time (inconsistent wording, a
    scanned bill with a noisier text layer, ...): when the header search
    fails outright, these remembered positions are tried as a fallback
    instead of giving up and dumping the whole document into the no-
    header free-text heuristic, which found nothing useful at all on the
    two real multi-column invoices this was built against."""

    __tablename__ = "supplier_scan_templates"

    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), unique=True)
    qty_x_frac: Mapped[float] = mapped_column(Float)
    rate_x_frac: Mapped[float | None] = mapped_column(Float, nullable=True)
    amount_x_frac: Mapped[float | None] = mapped_column(Float, nullable=True)


class Purchase(TimestampedBase):
    __tablename__ = "purchases"

    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    manufacturing_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturing_companies.id"), nullable=True
    )
    bill_no: Mapped[str] = mapped_column(String)
    bill_date: Mapped[str] = mapped_column(String)
    financial_year: Mapped[str] = mapped_column(String)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list["PurchaseItem"]] = relationship(
        back_populates="purchase", cascade="all, delete-orphan"
    )
    component_items: Mapped[list["PurchaseComponentItem"]] = relationship(
        back_populates="purchase", cascade="all, delete-orphan"
    )
    supplier = relationship("Supplier")


class PurchaseItem(TimestampedBase):
    __tablename__ = "purchase_items"

    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    gst_pct: Mapped[float] = mapped_column(Float, default=0.0)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    batch_no: Mapped[str | None] = mapped_column(String, nullable=True)

    purchase: Mapped[Purchase] = relationship(back_populates="items")
    product = relationship("Product")


class StockMovement(TimestampedBase):
    __tablename__ = "stock_movements"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    # Which authorised company this stock is held against -- a shop
    # selling the "same" catalog variant sourced from two different
    # manufacturers (e.g. a 16mm lateral bought from both Basant and
    # Paragon) keeps their balances separate, never pooled into one
    # number, matching how the regulatory Stock Book is already kept
    # one-per-company. Null for stock moved before this field existed,
    # or for an invoice/challan with no company of its own -- that
    # legacy/unassigned stock is its own bucket, never silently merged
    # into a real company's balance.
    manufacturing_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturing_companies.id"), nullable=True
    )
    movement_type: Mapped[str] = mapped_column(String)  # in / out
    reference_type: Mapped[str] = mapped_column(String)  # purchase / invoice / adjustment
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    balance_after: Mapped[float] = mapped_column(Float, default=0.0)
    financial_year: Mapped[str] = mapped_column(String)
    moved_at: Mapped[str] = mapped_column(String)

    product = relationship("Product")


class PurchaseComponentItem(TimestampedBase):
    """A bill's quantities against the nine fixed BIS micro-irrigation
    component categories (see app/services/bis_categories.py) -- the
    Annexure 5(A) / Stock Book side of a purchase, entirely separate from
    the catalog-priced PurchaseItem rows used for the shop's own stock
    widget."""

    __tablename__ = "purchase_component_items"

    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"))
    category_code: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)

    purchase: Mapped[Purchase] = relationship(back_populates="component_items")


class ComponentOpeningBalance(TimestampedBase):
    """The one figure of the year that is typed, per authorised company and
    BIS component category — every later month's balance-register total is
    carried forward and computed, never typed (see app/services/ledger.py)."""

    __tablename__ = "component_opening_balances"

    manufacturing_company_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_companies.id"))
    financial_year: Mapped[str] = mapped_column(String)
    category_code: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)


class GstrFiling(TimestampedBase):
    """GSTR-3B / GSTR-1 filed-on dates, one row per authorised company per
    month of a financial year -- matches the reference Purchase Register's
    own per-month (not per-bill) filing fields."""

    __tablename__ = "gstr_filings"

    manufacturing_company_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_companies.id"))
    financial_year: Mapped[str] = mapped_column(String)
    month: Mapped[int] = mapped_column(Integer)  # calendar month number, 1-12
    gstr3b_filed_on: Mapped[str | None] = mapped_column(String, nullable=True)
    gstr1_filed_on: Mapped[str | None] = mapped_column(String, nullable=True)
