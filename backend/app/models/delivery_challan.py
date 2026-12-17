from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class DeliveryChallan(TenantBase):
    """What was actually handed to the farmer on one visit -- items and
    quantities only, deliberately with no rate/amount anywhere on this
    model. Costing already lives on the Quotation/Invoice; a delivery
    challan proves what left the shop, not what it's worth. A scheme
    file can have more than one of these over time (material delivered
    across several visits), each its own numbered document."""

    __tablename__ = "delivery_challans"
    # See models/billing.py Quotation's own __table_args__ comment --
    # same fix: challan_number unique per business, not globally.
    __table_args__ = (UniqueConstraint("business_id", "challan_number", name="uq_delivery_challans_business_number"),)

    scheme_file_id: Mapped[int] = mapped_column(ForeignKey("scheme_files.id"))
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    challan_number: Mapped[str] = mapped_column(String)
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
    # What this delivery is actually against -- lets the ordered/delivered/
    # balance reconciliation in services/delivery_reconciliation.py sum
    # "how much of this quotation line has been delivered so far" across
    # every challan for the file, instead of a challan being a freestanding
    # list with no link back to what was quoted.
    quotation_item_id: Mapped[int | None] = mapped_column(ForeignKey("quotation_items.id"), nullable=True)
    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String, default="No.")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # Which real purchase lot/BIS compliance number actually left the
    # shop on this delivery -- picked when the challan is drafted, the
    # same purchase-batches lookup BoqTable already uses (never typed
    # freely for batch_no).
    batch_no: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_no: Mapped[str | None] = mapped_column(String, nullable=True)

    challan: Mapped[DeliveryChallan] = relationship(back_populates="items")
