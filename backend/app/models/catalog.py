from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class ProductCategory(TenantBase):
    __tablename__ = "product_categories"

    name: Mapped[str] = mapped_column(String)
    section: Mapped[str] = mapped_column(String, default="fixed_cost")  # fixed_cost / pvc_fittings
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # One of app.services.bis_categories.BIS_CATEGORY_CODES, when this
    # catalog category corresponds honestly to one of the nine fixed
    # Annexure 5(A)/D component categories (e.g. "Pipe" -> "pvc_pipe").
    # Left null rather than guessed for categories with no clean match.
    component_category: Mapped[str | None] = mapped_column(String, nullable=True)

    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Product(TenantBase):
    __tablename__ = "products"

    category_id: Mapped[int] = mapped_column(ForeignKey("product_categories.id"))
    size_spec: Mapped[str] = mapped_column(String)
    unit: Mapped[str] = mapped_column(String, default="No.")
    govt_rate_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    default_rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    # The combined (CGST+SGST) GST rate the shop is actually charged when
    # IT buys this product from a supplier -- an input/purchase-side rate,
    # never the sale-side rate charged to the farmer. Those two legitimately
    # differ for subsidized drip-irrigation equipment: Pipe and PVC
    # Fittings purchases are taxed at 18%, while a Quotation/Invoice to the
    # farmer stays at its own flat rate regardless of product (unchanged --
    # see quotation_engine.py, never varied per item). This field only
    # pre-fills Purchase entry's own per-line GST% field (still freely
    # editable there); it is never read anywhere in the sale/quotation
    # path. Defaults to 0 (no suggestion) for anything not seeded
    # explicitly, matching PurchaseItem.gst_pct's own existing default.
    gst_pct: Mapped[float] = mapped_column(Float, default=0.0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    category: Mapped[ProductCategory] = relationship(back_populates="products")


class ProductRate(TimestampedBase):
    __tablename__ = "product_rates"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("farmers.id"), nullable=True)
    rate_paise: Mapped[int] = mapped_column(Integer)
    effective_from: Mapped[str | None] = mapped_column(String, nullable=True)


class BoqItem(TimestampedBase):
    __tablename__ = "boq_items"

    scheme_file_id: Mapped[int] = mapped_column(ForeignKey("scheme_files.id"))
    design_id: Mapped[int | None] = mapped_column(ForeignKey("designs.id"), nullable=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    name: Mapped[str] = mapped_column(String)
    batch_no: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_no: Mapped[str | None] = mapped_column(String, nullable=True)
    size_spec: Mapped[str | None] = mapped_column(String, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    govt_rate_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rate_paise: Mapped[int] = mapped_column(Integer, default=0)
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    section: Mapped[str] = mapped_column(String, default="fixed_cost")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    scheme_file = relationship("SchemeFile", back_populates="boq_items")
