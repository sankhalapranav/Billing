"""Stock is a derived ledger, never hand-typed — matching the reference
Stock Book's own rule ("goods in are Purchase receipts, goods out are
Sales/Invoice bills, the balance is one running from the other")."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CashSale, DeliveryChallan, Invoice, Purchase, StockMovement
from app.services.ledger import current_financial_year


class NegativeStockError(Exception):
    """Raised instead of silently letting a product's balance go below
    zero -- the router turns this into a 400 with the product/shortfall
    named, rather than a vague failure."""

    def __init__(self, product_id: int, shortfall: float):
        self.product_id = product_id
        self.shortfall = shortfall
        super().__init__(f"Not enough stock for product {product_id} (short by {shortfall:g}).")


def _current_balance(db: Session, business_id: int, product_id: int, manufacturing_company_id: int | None) -> float:
    last = (
        db.query(StockMovement)
        .filter(
            StockMovement.business_id == business_id,
            StockMovement.product_id == product_id,
            StockMovement.manufacturing_company_id == manufacturing_company_id,
        )
        .order_by(StockMovement.id.desc())
        .first()
    )
    return last.balance_after if last else 0.0


def post_purchase_stock_in(db: Session, purchase: Purchase) -> None:
    company_id = purchase.manufacturing_company_id
    for item in purchase.items:
        balance = _current_balance(db, purchase.business_id, item.product_id, company_id) + item.quantity
        db.add(
            StockMovement(
                business_id=purchase.business_id,
                product_id=item.product_id,
                manufacturing_company_id=company_id,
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
    fy = current_financial_year()
    company_id = invoice.manufacturing_company_id
    for item in invoice.items:
        if item.product_id is None:
            continue
        balance = _current_balance(db, invoice.business_id, item.product_id, company_id) - item.quantity
        db.add(
            StockMovement(
                business_id=invoice.business_id,
                product_id=item.product_id,
                manufacturing_company_id=company_id,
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


def post_cash_sale_stock_out(db: Session, cash_sale: CashSale) -> None:
    """A cash-and-carry line with no product_id (a one-off typed item,
    e.g. a service charge) never touches stock -- only lines actually
    picked from Products do. Not tied to any manufacturing company (a
    counter sale of misc goods has none of its own), so this always posts
    against the same null-company bucket legacy/unassigned stock already
    uses, matching Invoice's own permissive (non-blocking) behavior
    rather than Delivery Challan's stricter one."""
    fy = current_financial_year()
    for item in cash_sale.items:
        if item.product_id is None:
            continue
        balance = _current_balance(db, cash_sale.business_id, item.product_id, None) - item.quantity
        db.add(
            StockMovement(
                business_id=cash_sale.business_id,
                product_id=item.product_id,
                manufacturing_company_id=None,
                movement_type="out",
                reference_type="cash_sale",
                reference_id=cash_sale.id,
                quantity=item.quantity,
                balance_after=balance,
                financial_year=fy,
                moved_at=cash_sale.date,
            )
        )
    db.commit()


def post_delivery_challan_stock_out(db: Session, challan: DeliveryChallan, allow_negative: bool = False) -> None:
    """Stock drops by the quantity actually handed over on this one visit
    -- never by creating a quotation or invoice, and never by more than
    what's really in stock unless the shop has explicitly turned on the
    owner-controlled exception (Settings.allow_negative_stock). Raises
    NegativeStockError and posts nothing at all if any line would go
    negative and the exception isn't on -- an all-or-nothing challan,
    never a half-posted one."""
    from app.models import SchemeFile

    fy = current_financial_year()
    scheme_file = db.get(SchemeFile, challan.scheme_file_id)
    company_id = scheme_file.manufacturing_company_id if scheme_file else None
    if not allow_negative:
        # A running projection per product, not an independent check per
        # line -- two lines for the same product in one challan must not
        # each pass a check that only accounts for the other's deduction.
        projected_balance: dict[int, float] = {}
        for item in challan.items:
            if item.product_id is None:
                continue
            if item.product_id not in projected_balance:
                projected_balance[item.product_id] = _current_balance(db, challan.business_id, item.product_id, company_id)
            projected_balance[item.product_id] -= item.quantity
            if projected_balance[item.product_id] < 0:
                raise NegativeStockError(item.product_id, -projected_balance[item.product_id])

    for item in challan.items:
        if item.product_id is None:
            continue
        balance = _current_balance(db, challan.business_id, item.product_id, company_id) - item.quantity
        db.add(
            StockMovement(
                business_id=challan.business_id,
                product_id=item.product_id,
                manufacturing_company_id=company_id,
                movement_type="out",
                reference_type="delivery_challan",
                reference_id=challan.id,
                quantity=item.quantity,
                balance_after=balance,
                financial_year=fy,
                moved_at=challan.date,
            )
        )
    db.commit()
