"""Purchase Register (Annexure 5A), Sales Register (Annexure D) and Stock
Book arithmetic, matching the reference "DRIP" application's own three
screens (see REFERENCE_ANALYSIS.md sections 9-11 and the government
Parishisht 5(अ)/ड forms) -- one company's micro-irrigation component
trail at a time, tracked in the nine fixed BIS categories
(app/services/bis_categories.py), never the shop's own arbitrary product
catalog.

Every figure below is computed live from PurchaseComponentItem/InvoiceItem
rows on each call, never cached -- so correcting an old bill changes every
later month's balance automatically, with nothing to go stale. The only
hand-typed figure in the whole system is a company's opening balance per
category for a financial year (ComponentOpeningBalance); every later
month's opening is just the month before's closing, and every year's
opening is either that typed figure or, if none was typed, the previous
financial year's own computed closing balance.

- Purchase Register: each month's Total = that month's opening (the month
  before's Total) + that month's own bills. Never just the month's receipts.
- Sales Register: TOTAL SALES is a running year-to-date figure - brought
  forward from the month before, plus this month's sales. It starts at nil
  every April.
- Stock Book: never typed. Balance = opening stock + everything purchased
  so far this year - everything sold so far this year. It is the one place
  both registers must agree.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.models import (
    ComponentOpeningBalance,
    Farmer,
    GstrFiling,
    Invoice,
    InvoiceItem,
    LandParcel,
    ManufacturingCompany,
    Product,
    ProductCategory,
    Purchase,
    PurchaseComponentItem,
    Scheme,
    SchemeFile,
    Taluka,
    Village,
)
from app.services.bis_categories import (
    BIS_CATEGORIES,
    BIS_CATEGORY_CODES,
    SPRINKLER_CODES,
    STOCK_BOOK_CATEGORIES,
)

FY_MONTHS = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]
MONTH_NAMES_EN = {
    4: "April", 5: "May", 6: "June", 7: "July", 8: "August", 9: "September",
    10: "October", 11: "November", 12: "December", 1: "January", 2: "February", 3: "March",
}
# Matches the real government Parishisht 5(अ)/ड forms' own month headers
# (e.g. "महिना :- एप्रिल", "एप्रिल निरंकर").
MONTH_NAMES_MR = {
    4: "एप्रिल", 5: "मे", 6: "जून", 7: "जुलै", 8: "ऑगस्ट", 9: "सप्टेंबर",
    10: "ऑक्टोबर", 11: "नोव्हेंबर", 12: "डिसेंबर", 1: "जानेवारी", 2: "फेब्रुवारी", 3: "मार्च",
}

_MAX_FY_LOOKBACK = 25
NON_SUBSIDIZED_LABEL_EN = "Non-subsidized sale"
NON_SUBSIDIZED_LABEL_MR = "विना अनुदानित विक्री"

_CATEGORY_LOOKUP = {c.code: c for c in BIS_CATEGORIES}


def _category_list() -> list[dict]:
    return [
        {
            "code": c.code,
            "label": c.label,
            "bis_note": c.bis_note,
            "unit": c.unit,
            "group": c.group,
            "label_mr": c.label_mr,
            "unit_mr": c.unit_mr,
        }
        for c in BIS_CATEGORIES
    ]


def _zero_by_category() -> dict[str, float]:
    return {code: 0.0 for code in BIS_CATEGORY_CODES}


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


def set_opening_balances(
    db: Session, business_id: int, company_id: int, financial_year: str, quantities: dict[str, float]
) -> None:
    for code, qty in quantities.items():
        row = (
            db.query(ComponentOpeningBalance)
            .filter_by(business_id=business_id, manufacturing_company_id=company_id, financial_year=financial_year, category_code=code)
            .first()
        )
        if row:
            row.quantity = qty
        else:
            db.add(
                ComponentOpeningBalance(
                    business_id=business_id,
                    manufacturing_company_id=company_id,
                    financial_year=financial_year,
                    category_code=code,
                    quantity=qty,
                )
            )
    db.commit()


def _explicit_opening_balances(db: Session, business_id: int, company_id: int, financial_year: str) -> dict[str, float] | None:
    rows = (
        db.query(ComponentOpeningBalance)
        .filter_by(business_id=business_id, manufacturing_company_id=company_id, financial_year=financial_year)
        .all()
    )
    if not rows:
        return None
    balances = _zero_by_category()
    for row in rows:
        balances[row.category_code] = row.quantity
    return balances


def _company_has_activity(db: Session, business_id: int, company_id: int, financial_year: str) -> bool:
    if db.query(Purchase.id).filter(
        Purchase.business_id == business_id,
        Purchase.financial_year == financial_year,
        Purchase.manufacturing_company_id == company_id,
    ).first():
        return True
    start, end = fy_date_bounds(financial_year)
    if (
        db.query(Invoice.id)
        .join(SchemeFile, Invoice.scheme_file_id == SchemeFile.id)
        .filter(
            Invoice.business_id == business_id,
            Invoice.date >= start,
            Invoice.date <= end,
            SchemeFile.manufacturing_company_id == company_id,
        )
        .first()
    ):
        return True
    return False


def get_opening_balances(
    db: Session, business_id: int, company_id: int, financial_year: str, _depth: int = 0
) -> tuple[dict[str, float], bool]:
    """Returns (balances_by_category, is_explicit). is_explicit is False
    when carried from a previous year's computed closing balance (or
    defaulted to 0 with no history at all) rather than typed."""
    explicit = _explicit_opening_balances(db, business_id, company_id, financial_year)
    if explicit is not None:
        return explicit, True
    if _depth >= _MAX_FY_LOOKBACK:
        return _zero_by_category(), False
    prev_fy = previous_financial_year(financial_year)
    if (
        not _company_has_activity(db, business_id, company_id, prev_fy)
        and _explicit_opening_balances(db, business_id, company_id, prev_fy) is None
    ):
        return _zero_by_category(), False
    # Recurses through purchase_register (not stock_book, which reports the
    # 7 merged categories) so the carried-forward opening stays 9-wide.
    p_reg = purchase_register(db, business_id, company_id, prev_fy, _depth=_depth + 1)
    s_reg = sales_register(db, prev_fy, business_id=business_id, company_id=company_id)
    closing = dict(p_reg["opening_balances"])
    for code in BIS_CATEGORY_CODES:
        closing[code] = (
            p_reg["opening_balances"][code]
            + sum(m["receipts"].get(code, 0.0) for m in p_reg["months"])
            - sum(m["sales_qty"].get(code, 0.0) for m in s_reg["months"])
        )
    return closing, False


def _carry_forward_text(month: int, prev_name: str, opening: dict[str, float]) -> str:
    if month == 4:
        return "April's opening balance is the one figure of the year that is entered — every later month is carried from the month before it."
    nonzero = [(c, opening.get(c.code, 0.0)) for c in BIS_CATEGORIES if opening.get(c.code, 0.0)]
    if not nonzero:
        summary = "nothing"
    else:
        summary = ", ".join(f"{c.label} {qty:g}{c.unit}" for c, qty in nonzero)
    return f"{prev_name} closing → {MONTH_NAMES_EN[month]} opening: {summary}"


def get_gstr_filing(db: Session, business_id: int, company_id: int, financial_year: str, month: int) -> GstrFiling | None:
    return (
        db.query(GstrFiling)
        .filter_by(business_id=business_id, manufacturing_company_id=company_id, financial_year=financial_year, month=month)
        .first()
    )


def set_gstr_filing(
    db: Session,
    business_id: int,
    company_id: int,
    financial_year: str,
    month: int,
    gstr3b_filed_on: str | None,
    gstr1_filed_on: str | None,
) -> GstrFiling:
    row = get_gstr_filing(db, business_id, company_id, financial_year, month)
    if row:
        row.gstr3b_filed_on = gstr3b_filed_on
        row.gstr1_filed_on = gstr1_filed_on
    else:
        row = GstrFiling(
            business_id=business_id,
            manufacturing_company_id=company_id,
            financial_year=financial_year,
            month=month,
            gstr3b_filed_on=gstr3b_filed_on,
            gstr1_filed_on=gstr1_filed_on,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    return row


def purchase_register(db: Session, business_id: int, company_id: int, financial_year: str, _depth: int = 0) -> dict:
    company = db.get(ManufacturingCompany, company_id)
    opening, opening_is_explicit = get_opening_balances(db, business_id, company_id, financial_year, _depth)

    purchases = (
        db.query(Purchase)
        .filter(
            Purchase.business_id == business_id,
            Purchase.financial_year == financial_year,
            Purchase.manufacturing_company_id == company_id,
        )
        .order_by(Purchase.bill_date, Purchase.id)
        .all()
    )
    by_month: dict[int, list[Purchase]] = {m: [] for m in FY_MONTHS}
    for p in purchases:
        m = _month_of(p.bill_date)
        if m in by_month:
            by_month[m].append(p)

    running = dict(opening)
    months = []
    prev_name = None
    for m in FY_MONTHS:
        bills_this_month = by_month[m]
        month_opening = dict(running)
        receipts = _zero_by_category()
        bills_out = []
        for purchase in bills_this_month:
            quantities = _zero_by_category()
            for item in purchase.component_items:
                if item.category_code in quantities:
                    quantities[item.category_code] += item.quantity
                    receipts[item.category_code] += item.quantity
            bills_out.append({
                "id": purchase.id,
                "bill_no": purchase.bill_no,
                "bill_date": purchase.bill_date,
                "quantities": quantities,
            })
        for code in running:
            running[code] = running[code] + receipts.get(code, 0.0)
        filing = get_gstr_filing(db, business_id, company_id, financial_year, m)
        month_name = MONTH_NAMES_EN[m]
        months.append({
            "month": m,
            "name_en": month_name,
            "calendar_year": fy_calendar_year(financial_year, m),
            "is_nil": len(bills_this_month) == 0,
            "carry_forward_text": _carry_forward_text(m, prev_name or "", month_opening),
            "gstr3b_filed_on": filing.gstr3b_filed_on if filing else None,
            "gstr1_filed_on": filing.gstr1_filed_on if filing else None,
            "opening": month_opening,
            "receipts": receipts,
            "closing": dict(running),
            "bills": bills_out,
        })
        prev_name = month_name

    return {
        "financial_year": financial_year,
        "company_id": company_id,
        "company_name": company.name if company else None,
        "company_gstin": company.gstin if company else None,
        "categories": _category_list(),
        "opening_balances": opening,
        "opening_is_explicit": opening_is_explicit,
        "months": months,
        "closing_balances": running,
    }


def _sales_row(db: Session, inv: Invoice) -> dict:
    farmer = db.get(Farmer, inv.farmer_id)
    parcel = None
    village = None
    taluka = None
    scheme_name_en = NON_SUBSIDIZED_LABEL_EN
    scheme_name_mr = NON_SUBSIDIZED_LABEL_MR
    # The area actually under micro-irrigation (SchemeFile.irrigation_area_ha)
    # is a deliberately different figure from the parcel's own 7/12-recorded
    # area (area_712_ha) -- this app never conflates the two (see README
    # "7/12 recorded area kept strictly separate from the map-derived
    # area"), and "सूक्ष्म सिंचनाखालील क्षेत्र" on the real Parishisht ड form
    # means the former, not the latter.
    irrigation_area_ha = None
    if inv.scheme_file_id:
        sf = db.get(SchemeFile, inv.scheme_file_id)
        if sf:
            irrigation_area_ha = sf.irrigation_area_ha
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

    quantities = _zero_by_category()
    items = db.query(InvoiceItem).filter(InvoiceItem.invoice_id == inv.id, InvoiceItem.product_id.isnot(None)).all()
    for item in items:
        product = db.get(Product, item.product_id)
        category = db.get(ProductCategory, product.category_id) if product else None
        code = category.component_category if category else None
        if code in quantities:
            quantities[code] += item.quantity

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
        "irrigation_area_ha": irrigation_area_ha,
        "bill_date": inv.date,
        "bill_amount_paise": inv.total_paise,
        "quantities": quantities,
    }


def sales_register(db: Session, financial_year: str, business_id: int, company_id: int | None = None) -> dict:
    start, end = fy_date_bounds(financial_year)
    q = db.query(Invoice).filter(Invoice.business_id == business_id, Invoice.date >= start, Invoice.date <= end)
    if company_id is not None:
        q = q.join(SchemeFile, Invoice.scheme_file_id == SchemeFile.id).filter(
            SchemeFile.manufacturing_company_id == company_id
        )
    invoices = q.order_by(Invoice.date, Invoice.id).all()

    by_month: dict[int, list[Invoice]] = {m: [] for m in FY_MONTHS}
    for inv in invoices:
        m = _month_of(inv.date)
        if m in by_month:
            by_month[m].append(inv)

    running_qty = _zero_by_category()
    running_amount = 0
    months = []
    for m in FY_MONTHS:
        invs = by_month[m]
        brought_forward_qty = dict(running_qty)
        brought_forward_amount = running_amount
        rows = [_sales_row(db, inv) for inv in invs]
        month_qty = _zero_by_category()
        month_amount = 0
        for r in rows:
            for code, qty in r["quantities"].items():
                month_qty[code] += qty
            month_amount += r["bill_amount_paise"]
        for code in running_qty:
            running_qty[code] += month_qty.get(code, 0.0)
        running_amount += month_amount
        months.append({
            "month": m,
            "name_en": MONTH_NAMES_EN[m],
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
        "company_id": company_id,
        "categories": _category_list(),
        "months": months,
        "grand_total_qty": running_qty,
        "grand_total_amount_paise": running_amount,
    }


def _merge_sprinkler(values: dict[str, float]) -> dict[str, float]:
    merged = {c.code: values.get(c.code, 0.0) for c in STOCK_BOOK_CATEGORIES if c.code != "sprinkler_set"}
    merged["sprinkler_set"] = sum(values.get(code, 0.0) for code in SPRINKLER_CODES)
    return merged


def stock_book(db: Session, business_id: int, company_id: int, financial_year: str, _depth: int = 0) -> dict:
    company = db.get(ManufacturingCompany, company_id)
    p_reg = purchase_register(db, business_id, company_id, financial_year, _depth)
    s_reg = sales_register(db, financial_year, business_id=business_id, company_id=company_id)

    opening = p_reg["opening_balances"]
    total_purchased = _zero_by_category()
    for m in p_reg["months"]:
        for code, qty in m["receipts"].items():
            total_purchased[code] += qty
    total_sold = _zero_by_category()
    for m in s_reg["months"]:
        for code, qty in m["sales_qty"].items():
            total_sold[code] += qty
    # Balance = opening stock + everything purchased so far this year -
    # everything sold so far this year (never typed -- see module docstring).
    closing_9 = {code: opening[code] + total_purchased[code] - total_sold[code] for code in BIS_CATEGORY_CODES}

    opening = _merge_sprinkler(opening)
    closing = _merge_sprinkler(closing_9)

    purchase_bills = []
    for m in p_reg["months"]:
        for bill in m["bills"]:
            purchase_bills.append({
                "id": bill["id"],
                "company_name": p_reg["company_name"],
                "gstin": p_reg["company_gstin"],
                "bill_no": bill["bill_no"],
                "bill_date": bill["bill_date"],
                "quantities": _merge_sprinkler(bill["quantities"]),
            })

    sales_bills = []
    for m in s_reg["months"]:
        for row in m["rows"]:
            sales_bills.append({
                "farmer_name": row["farmer_name"],
                "village_en": row["village_en"],
                "taluka_en": row["taluka_en"],
                "area_ha": row["area_ha"],
                "invoice_number": row["invoice_number"],
                "bill_date": row["bill_date"],
                "bill_amount_paise": row["bill_amount_paise"],
                "quantities": _merge_sprinkler(row["quantities"]),
            })

    return {
        "financial_year": financial_year,
        "company_id": company_id,
        "company_name": company.name if company else None,
        "categories": [
            {"code": c.code, "label": c.label, "unit": c.unit, "label_mr": c.label_mr, "unit_mr": c.unit_mr}
            for c in STOCK_BOOK_CATEGORIES
        ],
        "opening_balances": opening,
        "purchase_bills": purchase_bills,
        "sales_bills": sales_bills,
        "closing_balances": closing,
    }
