from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class ProductCategory(TimestampedBase):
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


class Product(TimestampedBase):
    __tablename__ = "products"

    category_id: Mapped[int] = mapped_column(ForeignKey("product_categories.id"))
    size_spec: Mapped[str] = mapped_column(String)
    unit: Mapped[str] = mapped_column(String, default="No.")
    govt_rate_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    default_rate_paise: Mapped[int] = mapped_column(Integer, default=0)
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
