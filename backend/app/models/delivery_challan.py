from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class DeliveryChallan(TimestampedBase):
    """What was actually handed to the farmer on one visit -- items and
    quantities only, deliberately with no rate/amount anywhere on this
    model. Costing already lives on the Quotation/Invoice; a delivery
    challan proves what left the shop, not what it's worth. A scheme
    file can have more than one of these over time (material delivered
    across several visits), each its own numbered document."""

    __tablename__ = "delivery_challans"

    scheme_file_id: Mapped[int] = mapped_column(ForeignKey("scheme_files.id"))
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    challan_number: Mapped[str] = mapped_column(String, unique=True)
    date: Mapped[str] = mapped_column(String)
    note: Mapped[str | None] = mapped_column(String, nullable=True)

    items: Mapped[list["DeliveryChallanItem"]] = relationship(
        back_populates="challan", cascade="all, delete-orphan", order_by="DeliveryChallanItem.sort_order"
    )
    farmer = relationship("Farmer")


class DeliveryChallanItem(TimestampedBase):
    __tablename__ = "delivery_challan_items"

    challan_id: Mapped[int] = mapped_column(ForeignKey("delivery_challans.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    challan: Mapped[DeliveryChallan] = relationship(back_populates="items")
