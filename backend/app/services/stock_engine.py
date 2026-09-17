"""Stock is a derived ledger, never hand-typed — matching the reference
Stock Book's own rule ("goods in are Purchase receipts, goods out are
Sales/Invoice bills, the balance is one running from the other")."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Invoice, Purchase, StockMovement
from app.services.numbering import financial_year_label


def _current_balance(db: Session, product_id: int) -> float:
    last = (
        db.query(StockMovement)
        .filter(StockMovement.product_id == product_id)
        .order_by(StockMovement.id.desc())
        .first()
    )
    return last.balance_after if last else 0.0


def post_purchase_stock_in(db: Session, purchase: Purchase) -> None:
    for item in purchase.items:
        balance = _current_balance(db, item.product_id) + item.quantity
        db.add(
            StockMovement(
                product_id=item.product_id,
                movement_type="in",
                reference_type="purchase",
                reference_id=purchase.id,
                quantity=item.quantity,
                balance_after=balance,
                financial_year=purchase.financial_year,
                moved_at=purchase.bill_date,
            )
        )
    db.commit()


def post_invoice_stock_out(db: Session, invoice: Invoice) -> None:
    fy = financial_year_label(datetime.now().year)
    for item in invoice.items:
        if item.product_id is None:
            continue
        balance = _current_balance(db, item.product_id) - item.quantity
        db.add(
            StockMovement(
                product_id=item.product_id,
                movement_type="out",
                reference_type="invoice",
                reference_id=invoice.id,
                quantity=item.quantity,
                balance_after=balance,
                financial_year=fy,
                moved_at=invoice.date,
            )
        )
    db.commit()
