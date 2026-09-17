"""Financial-year ledger arithmetic for the Purchase Register (Annexure 5A),
Sales Register (Annexure D) and Stock Book — the three books a dealer
reconciles for a subsidy audit (see REFERENCE_ANALYSIS.md sections 9-11 and
the reference "Parishisht D" sales-register PDF).

Every figure below is computed live from Purchase/Invoice rows on each call,
never cached — so correcting an old bill changes every later month's balance
automatically, with nothing to go stale. The only hand-typed figure in the
whole system is a product's opening balance for a financial year (April's
opening), stored in StockOpeningBalance; every later month's opening is just
the month before's closing, and every year's opening is either that typed
figure or, if none was typed, the previous financial year's own computed
closing balance.

- Purchase Register: each month's Total = that month's opening (the month
  before's Total) + that month's own bills. Never just the month's receipts.
- Sales Register: TOTAL SALES is a running year-to-date figure - brought
  forward from the month before, plus this month's sales. It starts at nil
  every April.
- Stock Book: never typed. Balance = opening stock + everything purchased
  so far this year - everything sold so far this year. It is the one place
  the two registers must agree.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.models import (
    Farmer,
    Invoice,
    InvoiceItem,
    LandParcel,
    ManufacturingCompany,
    Product,
    ProductCategory,
    Purchase,
    PurchaseItem,
    Scheme,
    SchemeFile,
    StockOpeningBalance,
    Taluka,
    Village,
)

FY_MONTHS = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]
MONTH_NAMES_EN = {
    4: "April", 5: "May", 6: "June", 7: "July", 8: "August", 9: "September",
    10: "October", 11: "November", 12: "December", 1: "January", 2: "February", 3: "March",
}
MONTH_NAMES_MR = {
    4: "एप्रिल", 5: "मे", 6: "जून", 7: "जुलै", 8: "ऑगस्ट", 9: "सप्टेंबर",
    10: "ऑक्टोबर", 11: "नोव्हेंबर", 12: "डिसेंबर", 1: "जानेवारी", 2: "फेब्रुवारी", 3: "मार्च",
}

_MAX_FY_LOOKBACK = 25
NON_SUBSIDIZED_LABEL_EN = "Non-subsidized sale"
NON_SUBSIDIZED_LABEL_MR = "विना अनुदानित विक्री"


def current_financial_year() -> str:
    today = date.today()
    start_year = today.year if today.month >= 4 else today.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def previous_financial_year(financial_year: str) -> str:
    start_year = int(financial_year.split("-")[0])
    return f"{start_year - 1}-{str(start_year)[-2:]}"


def fy_calendar_year(financial_year: str, month: int) -> int:
    start_year = int(financial_year.split("-")[0])
    return start_year if month >= 4 else start_year + 1


def fy_date_bounds(financial_year: str) -> tuple[str, str]:
    start_year = int(financial_year.split("-")[0])
    return f"{start_year:04d}-04-01", f"{start_year + 1:04d}-03-31"


def _month_of(date_str: str) -> int | None:
    try:
        return int(date_str.split("-")[1])
    except (IndexError, ValueError):
        return None


def _product_label(product: Product) -> str:
    category = product.category
    name = category.name if category else ""
    return f"{name} — {product.size_spec}" if name else product.size_spec


def _product_summaries(db: Session, product_ids: set[int]) -> list[dict]:
    if not product_ids:
        return []
    products = (
        db.query(Product)
        .filter(Product.id.in_(product_ids))
        .join(ProductCategory)
        .order_by(ProductCategory.sort_order, Product.sort_order)
        .all()
    )
    return [
        {"id": p.id, "label": _product_label(p), "unit": p.unit}
        for p in products
    ]


def set_opening_balance(db: Session, product_id: int, financial_year: str, quantity: float) -> StockOpeningBalance:
    row = (
        db.query(StockOpeningBalance)
        .filter_by(product_id=product_id, financial_year=financial_year)
        .first()
    )
    if row:
        row.quantity = quantity
    else:
        row = StockOpeningBalance(product_id=product_id, financial_year=financial_year, quantity=quantity)
        db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _explicit_opening_balance(db: Session, product_id: int, financial_year: str) -> StockOpeningBalance | None:
    return (
        db.query(StockOpeningBalance)
        .filter_by(product_id=product_id, financial_year=financial_year)
        .first()
    )


def _product_has_activity(db: Session, product_id: int, financial_year: str) -> bool:
    if (
        db.query(PurchaseItem.id)
        .join(Purchase)
        .filter(Purchase.financial_year == financial_year, PurchaseItem.product_id == product_id)
        .first()
    ):
        return True
    start, end = fy_date_bounds(financial_year)
    if (
        db.query(InvoiceItem.id)
        .join(Invoice)
        .filter(Invoice.date >= start, Invoice.date <= end, InvoiceItem.product_id == product_id)
        .first()
    ):
        return True
    return False


def get_opening_balance(
    db: Session, product_id: int, financial_year: str, _depth: int = 0
) -> tuple[float, bool]:
    """Returns (quantity, is_explicit). is_explicit is False when the value
    was auto-carried from a previous year's computed closing balance (or
    defaulted to 0 with no history at all) rather than typed."""
    explicit = _explicit_opening_balance(db, product_id, financial_year)
    if explicit:
        return explicit.quantity, True
    if _depth >= _MAX_FY_LOOKBACK:
        return 0.0, False
    prev_fy = previous_financial_year(financial_year)
    if not _product_has_activity(db, product_id, prev_fy) and not _explicit_opening_balance(db, product_id, prev_fy):
        return 0.0, False
    prev_book = stock_book(db, prev_fy, product_id=product_id, _depth=_depth + 1)
    closing = prev_book["closing_balances"].get(product_id, 0.0)
    return closing, False


def _purchase_products_for_fy(db: Session, financial_year: str, company_id: int | None) -> set[int]:
    q = db.query(PurchaseItem.product_id).join(Purchase).filter(Purchase.financial_year == financial_year)
    if company_id is not None:
        q = q.filter(Purchase.manufacturing_company_id == company_id)
    ids = {row[0] for row in q.all()}
    opening_q = db.query(StockOpeningBalance.product_id).filter(StockOpeningBalance.financial_year == financial_year)
    ids |= {row[0] for row in opening_q.all()}
    return ids


def purchase_register(
    db: Session, financial_year: str, company_id: int | None = None, _depth: int = 0
) -> dict:
    product_ids = _purchase_products_for_fy(db, financial_year, company_id)
    products = _product_summaries(db, product_ids)

    opening_balances: dict[int, float] = {}
    opening_is_explicit: dict[int, bool] = {}
    for p in products:
        qty, explicit = get_opening_balance(db, p["id"], financial_year, _depth)
        opening_balances[p["id"]] = qty
        opening_is_explicit[p["id"]] = explicit

    q = db.query(Purchase).filter(Purchase.financial_year == financial_year)
    if company_id is not None:
        q = q.filter(Purchase.manufacturing_company_id == company_id)
    purchases = q.order_by(Purchase.bill_date, Purchase.id).all()

    by_month: dict[int, list[Purchase]] = {m: [] for m in FY_MONTHS}
    for p in purchases:
        m = _month_of(p.bill_date)
        if m in by_month:
            by_month[m].append(p)

    running = dict(opening_balances)
    months = []
    for m in FY_MONTHS:
        bills_this_month = by_month[m]
        month_opening = dict(running)
        receipts = {pid: 0.0 for pid in opening_balances}
        bills_out = []
        for purchase in bills_this_month:
            company = db.get(ManufacturingCompany, purchase.manufacturing_company_id) if purchase.manufacturing_company_id else None
            quantities: dict[int, float] = {}
            for item in purchase.items:
                quantities[item.product_id] = quantities.get(item.product_id, 0.0) + item.quantity
                receipts[item.product_id] = receipts.get(item.product_id, 0.0) + item.quantity
            bills_out.append({
                "id": purchase.id,
                "bill_no": purchase.bill_no,
                "bill_date": purchase.bill_date,
                "company_name": company.name if company else None,
                "gstin": company.gstin if company else None,
                "gstr3b_filed_on": purchase.gstr3b_filed_on,
                "gstr1_filed_on": purchase.gstr1_filed_on,
                "quantities": quantities,
                "total_paise": purchase.total_paise,
            })
        for pid in running:
            running[pid] = running[pid] + receipts.get(pid, 0.0)
        months.append({
            "month": m,
            "name_en": MONTH_NAMES_EN[m],
            "name_mr": MONTH_NAMES_MR[m],
            "calendar_year": fy_calendar_year(financial_year, m),
            "is_nil": len(bills_this_month) == 0,
            "opening": month_opening,
            "receipts": receipts,
            "closing": dict(running),
            "bills": bills_out,
        })

    return {
        "financial_year": financial_year,
        "company_id": company_id,
        "products": products,
        "opening_balances": opening_balances,
        "opening_is_explicit": opening_is_explicit,
        "months": months,
        "closing_balances": running,
    }


def _sales_products_for_fy(db: Session, financial_year: str) -> set[int]:
    start, end = fy_date_bounds(financial_year)
    q = (
        db.query(InvoiceItem.product_id)
        .join(Invoice)
        .filter(Invoice.date >= start, Invoice.date <= end, InvoiceItem.product_id.isnot(None))
    )
    return {row[0] for row in q.all()}


def _sales_row(db: Session, inv: Invoice) -> dict:
    farmer = db.get(Farmer, inv.farmer_id)
    parcel = None
    village = None
    taluka = None
    scheme_name_en = NON_SUBSIDIZED_LABEL_EN
    scheme_name_mr = NON_SUBSIDIZED_LABEL_MR
    if inv.scheme_file_id:
        sf = db.get(SchemeFile, inv.scheme_file_id)
        if sf:
            scheme = db.get(Scheme, sf.scheme_id)
            if scheme:
                scheme_name_en = scheme.name_en
                scheme_name_mr = scheme.name_mr
            if sf.land_parcel_id:
                parcel = db.get(LandParcel, sf.land_parcel_id)
                if parcel:
                    if parcel.village_id:
                        village = db.get(Village, parcel.village_id)
                    if parcel.taluka_id:
                        taluka = db.get(Taluka, parcel.taluka_id)

    quantities: dict[int, float] = {}
    for item in db.query(InvoiceItem).filter(InvoiceItem.invoice_id == inv.id, InvoiceItem.product_id.isnot(None)):
        quantities[item.product_id] = quantities.get(item.product_id, 0.0) + item.quantity

    return {
        "invoice_number": inv.invoice_number,
        "scheme_name_en": scheme_name_en,
        "scheme_name_mr": scheme_name_mr,
        "farmer_name": farmer.name if farmer else "",
        "village_en": village.name_en if village else "",
        "village_mr": village.name_mr if village else "",
        "taluka_en": taluka.name_en if taluka else "",
        "taluka_mr": taluka.name_mr if taluka else "",
        "area_ha": parcel.area_712_ha if parcel else None,
        "bill_date": inv.date,
        "bill_amount_paise": inv.total_paise,
        "quantities": quantities,
    }


def sales_register(db: Session, financial_year: str) -> dict:
    product_ids = _sales_products_for_fy(db, financial_year)
    products = _product_summaries(db, product_ids)

    start, end = fy_date_bounds(financial_year)
    invoices = (
        db.query(Invoice)
        .filter(Invoice.date >= start, Invoice.date <= end)
        .order_by(Invoice.date, Invoice.id)
        .all()
    )
    by_month: dict[int, list[Invoice]] = {m: [] for m in FY_MONTHS}
    for inv in invoices:
        m = _month_of(inv.date)
        if m in by_month:
            by_month[m].append(inv)

    running_qty = {pid: 0.0 for pid in product_ids}
    running_amount = 0
    months = []
    for m in FY_MONTHS:
        invs = by_month[m]
        brought_forward_qty = dict(running_qty)
        brought_forward_amount = running_amount
        rows = [_sales_row(db, inv) for inv in invs]
        month_qty = {pid: 0.0 for pid in product_ids}
        month_amount = 0
        for r in rows:
            for pid, qty in r["quantities"].items():
                month_qty[pid] = month_qty.get(pid, 0.0) + qty
            month_amount += r["bill_amount_paise"]
        for pid in running_qty:
            running_qty[pid] += month_qty.get(pid, 0.0)
        running_amount += month_amount
        months.append({
            "month": m,
            "name_en": MONTH_NAMES_EN[m],
            "name_mr": MONTH_NAMES_MR[m],
            "calendar_year": fy_calendar_year(financial_year, m),
            "is_nil": len(invs) == 0,
            "brought_forward_qty": brought_forward_qty,
            "brought_forward_amount_paise": brought_forward_amount,
            "sales_qty": month_qty,
            "sales_amount_paise": month_amount,
            "total_sales_qty": dict(running_qty),
            "total_sales_amount_paise": running_amount,
            "rows": rows,
        })

    return {
        "financial_year": financial_year,
        "products": products,
        "months": months,
        "grand_total_qty": running_qty,
        "grand_total_amount_paise": running_amount,
    }


def stock_book(
    db: Session, financial_year: str, company_id: int | None = None, product_id: int | None = None, _depth: int = 0
) -> dict:
    p_reg = purchase_register(db, financial_year, company_id, _depth)
    s_reg = sales_register(db, financial_year)

    product_ids = set(p_reg["opening_balances"]) | {pr["id"] for pr in s_reg["products"]}
    if product_id is not None:
        product_ids = {product_id}
    products = _product_summaries(db, product_ids)

    opening = {}
    for pid in product_ids:
        if pid in p_reg["opening_balances"]:
            opening[pid] = p_reg["opening_balances"][pid]
        else:
            qty, _ = get_opening_balance(db, pid, financial_year, _depth)
            opening[pid] = qty

    cum_purchase = {pid: 0.0 for pid in product_ids}
    cum_sale = {pid: 0.0 for pid in product_ids}
    months = []
    for pm, sm in zip(p_reg["months"], s_reg["months"]):
        goods_in = {pid: pm["receipts"].get(pid, 0.0) for pid in product_ids}
        goods_out = {pid: sm["sales_qty"].get(pid, 0.0) for pid in product_ids}
        for pid in product_ids:
            cum_purchase[pid] += goods_in[pid]
            cum_sale[pid] += goods_out[pid]
        balance = {pid: opening[pid] + cum_purchase[pid] - cum_sale[pid] for pid in product_ids}
        months.append({
            "month": pm["month"],
            "name_en": pm["name_en"],
            "name_mr": pm["name_mr"],
            "calendar_year": pm["calendar_year"],
            "goods_in": goods_in,
            "goods_out": goods_out,
            "balance": balance,
        })

    closing = months[-1]["balance"] if months else dict(opening)
    return {
        "financial_year": financial_year,
        "company_id": company_id,
        "products": products,
        "opening_balances": opening,
        "months": months,
        "closing_balances": closing,
    }
