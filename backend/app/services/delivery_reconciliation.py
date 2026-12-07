"""Ordered vs. delivered vs. pending, per quotation line -- a Quotation
or Invoice existing must never be read as "the material was handed
over"; only a Delivery Challan item linked back to that quotation line
counts as delivered.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import DeliveryChallan, DeliveryChallanItem, Quotation, QuotationItem


@dataclass
class ReconciliationLine:
    quotation_item_id: int
    product_id: int | None
    description: str
    unit: str
    ordered: float
    delivered: float
    balance: float


def delivered_so_far(db: Session, quotation_item_id: int, exclude_challan_id: int | None = None) -> float:
    q = db.query(DeliveryChallanItem).filter(DeliveryChallanItem.quotation_item_id == quotation_item_id)
    if exclude_challan_id is not None:
        q = q.filter(DeliveryChallanItem.challan_id != exclude_challan_id)
    return sum(i.quantity for i in q.all())


def reconciliation_for_scheme_file(db: Session, scheme_file_id: int) -> list[ReconciliationLine]:
    quotation = db.query(Quotation).filter(Quotation.scheme_file_id == scheme_file_id).first()
    if not quotation:
        return []
    lines = []
    for item in quotation.items:
        delivered = delivered_so_far(db, item.id)
        lines.append(
            ReconciliationLine(
                quotation_item_id=item.id,
                product_id=item.product_id,
                description=item.description,
                unit=item.unit,
                ordered=item.quantity,
                delivered=delivered,
                balance=round(item.quantity - delivered, 4),
            )
        )
    return lines
