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


class Purchase(TimestampedBase):
    __tablename__ = "purchases"

    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    manufacturing_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturing_companies.id"), nullable=True
    )
    bill_no: Mapped[str] = mapped_column(String)
    bill_date: Mapped[str] = mapped_column(String)
    gstr3b_filed_on: Mapped[str | None] = mapped_column(String, nullable=True)
    gstr1_filed_on: Mapped[str | None] = mapped_column(String, nullable=True)
    financial_year: Mapped[str] = mapped_column(String)
    total_paise: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list["PurchaseItem"]] = relationship(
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

    purchase: Mapped[Purchase] = relationship(back_populates="items")
    product = relationship("Product")


class StockMovement(TimestampedBase):
    __tablename__ = "stock_movements"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    movement_type: Mapped[str] = mapped_column(String)  # in / out
    reference_type: Mapped[str] = mapped_column(String)  # purchase / invoice / adjustment
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    balance_after: Mapped[float] = mapped_column(Float, default=0.0)
    financial_year: Mapped[str] = mapped_column(String)
    moved_at: Mapped[str] = mapped_column(String)

    product = relationship("Product")


class StockOpeningBalance(TimestampedBase):
    """The one figure of the year that is typed, per product — every month's
    balance-register total after this is carried forward and computed, never
    typed (see app/services/ledger.py)."""

    __tablename__ = "stock_opening_balances"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    financial_year: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)

    product = relationship("Product")
