from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    BoqItem,
    Business,
    CreditDebitNote,
    Product,
    ProductCategory,
    Purchase,
    PurchaseComponentItem,
    PurchaseItem,
    SchemeFile,
    Settings,
    Supplier,
    SupplierScanTemplate,
    Voucher,
)
from app.schemas import (
    GstrFilingIn,
    OpeningBalancesIn,
    PurchaseIn,
    PurchaseOut,
    SupplierIn,
    SupplierOut,
    SupplierScanTemplateIn,
    SupplierScanTemplateOut,
)
from app.services import ledger
from app.services.bis_categories import BIS_CATEGORY_CODES
from app.services.register_csv import PurchaseCsvError, parse_purchase_import_csv, render_purchase_register_csv
from app.services.register_print import render_purchase_register
from app.services.stock_engine import post_purchase_stock_in
from app.services.tenancy import get_active_business, get_owned_company

router = APIRouter(tags=["purchases"])
suppliers_router = APIRouter(prefix="/api/suppliers", tags=["suppliers"])


def _get_owned_supplier(db: Session, supplier_id: int, business: Business) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if not supplier or supplier.business_id != business.id:
        raise HTTPException(404, "Supplier not found")
    return supplier


@suppliers_router.get("", response_model=list[SupplierOut])
def list_suppliers(search: str | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    q = db.query(Supplier).filter(Supplier.business_id == business.id)
    if search:
        q = q.filter(Supplier.name.ilike(f"%{search}%"))
    return q.order_by(Supplier.name).all()


@suppliers_router.get("/{supplier_id}/scan-template", response_model=SupplierScanTemplateOut)
def get_supplier_scan_template(supplier_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_supplier(db, supplier_id, business)
    template = db.query(SupplierScanTemplate).filter_by(supplier_id=supplier_id).first()
    if not template:
        raise HTTPException(404, "No scan template saved for this supplier yet")
    return template


@suppliers_router.put("/{supplier_id}/scan-template", response_model=SupplierScanTemplateOut)
def put_supplier_scan_template(supplier_id: int, payload: SupplierScanTemplateIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Scan Bill calls this itself, silently, every time a parse finds
    the item table's header -- there is no separate "save template"
    button. Always just the most recently successful column positions
    for this supplier, upserted (one row per supplier)."""
    _get_owned_supplier(db, supplier_id, business)
    template = db.query(SupplierScanTemplate).filter_by(supplier_id=supplier_id).first()
    if template:
        for k, v in payload.model_dump().items():
            setattr(template, k, v)
    else:
        template = SupplierScanTemplate(supplier_id=supplier_id, **payload.model_dump())
        db.add(template)
    db.commit()
    db.refresh(template)
    return template


@suppliers_router.post("", response_model=SupplierOut)
def create_supplier(payload: SupplierIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    supplier = Supplier(**payload.model_dump(), business_id=business.id)
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@suppliers_router.get("/account-summary")
def suppliers_account_summary(db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Company Account -- the reference app's own running account per
    supplier/dealer: what we've bought from them (debit) against what
    we've paid them (Voucher rows, party_type="supplier") and any debit
    notes raised against their purchases (purchase returns), both
    credit. Mirrors the Farmer Account aging ledger (app/routers/
    farmers.py::farmer_ledger) but for the purchase side, and reuses
    the same Voucher/CreditDebitNote tables rather than a parallel
    payments store."""
    suppliers = db.query(Supplier).filter(Supplier.business_id == business.id).order_by(Supplier.name).all()
    if not suppliers:
        return []
    supplier_ids = [s.id for s in suppliers]

    purchased_by_supplier: dict[int, int] = {}
    for supplier_id, total in db.query(Purchase.supplier_id, Purchase.total_paise).filter(
        Purchase.supplier_id.in_(supplier_ids)
    ):
        purchased_by_supplier[supplier_id] = purchased_by_supplier.get(supplier_id, 0) + total

    paid_by_supplier: dict[int, int] = {}
    for party_id, amount in db.query(Voucher.party_id, Voucher.amount_paise).filter(
        Voucher.voucher_type == "payment", Voucher.party_type == "supplier", Voucher.party_id.in_(supplier_ids)
    ):
        paid_by_supplier[party_id] = paid_by_supplier.get(party_id, 0) + amount

    purchase_to_supplier = dict(db.query(Purchase.id, Purchase.supplier_id).filter(Purchase.supplier_id.in_(supplier_ids)))
    debit_notes_by_supplier: dict[int, int] = {}
    for purchase_id, total in db.query(CreditDebitNote.purchase_id, CreditDebitNote.total_paise).filter(
        CreditDebitNote.note_type == "debit", CreditDebitNote.purchase_id.in_(purchase_to_supplier.keys())
    ):
        supplier_id = purchase_to_supplier.get(purchase_id)
        if supplier_id:
            debit_notes_by_supplier[supplier_id] = debit_notes_by_supplier.get(supplier_id, 0) + total

    rows = []
    for s in suppliers:
        purchased = purchased_by_supplier.get(s.id, 0)
        paid = paid_by_supplier.get(s.id, 0)
        debit_notes = debit_notes_by_supplier.get(s.id, 0)
        rows.append(
            {
                "supplier_id": s.id,
                "supplier_name": s.name,
                "total_purchased_paise": purchased,
                "total_paid_paise": paid,
                "total_debit_notes_paise": debit_notes,
                "balance_paise": purchased - paid - debit_notes,
            }
        )
    rows.sort(key=lambda r: r["balance_paise"], reverse=True)
    return rows


@suppliers_router.get("/{supplier_id}/account")
def supplier_account_ledger(supplier_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    supplier = _get_owned_supplier(db, supplier_id, business)

    entries = []
    for p in db.query(Purchase).filter(Purchase.supplier_id == supplier_id).all():
        entries.append(
            {"date": p.bill_date, "type": "purchase", "reference": p.bill_no, "debit_paise": p.total_paise, "credit_paise": 0}
        )
        for note in db.query(CreditDebitNote).filter(
            CreditDebitNote.note_type == "debit", CreditDebitNote.purchase_id == p.id
        ):
            entries.append(
                {
                    "date": note.date,
                    "type": "debit_note",
                    "reference": note.note_number,
                    "debit_paise": 0,
                    "credit_paise": note.total_paise,
                }
            )
    for v in db.query(Voucher).filter(
        Voucher.voucher_type == "payment", Voucher.party_type == "supplier", Voucher.party_id == supplier_id
    ):
        entries.append(
            {"date": v.date, "type": "payment", "reference": v.voucher_number, "debit_paise": 0, "credit_paise": v.amount_paise}
        )

    entries.sort(key=lambda e: e["date"])
    balance = 0
    for e in entries:
        balance += e["debit_paise"] - e["credit_paise"]
        e["balance_paise"] = balance

    return {"supplier_id": supplier_id, "supplier_name": supplier.name, "entries": entries}


@router.get("/api/purchases", response_model=list[PurchaseOut])
def list_purchases(
    financial_year: str | None = None,
    company_id: int | None = None,
    supplier_id: int | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(Purchase).filter(Purchase.business_id == business.id)
    if financial_year:
        q = q.filter(Purchase.financial_year == financial_year)
    if company_id:
        q = q.filter(Purchase.manufacturing_company_id == company_id)
    if supplier_id:
        q = q.filter(Purchase.supplier_id == supplier_id)
    return q.order_by(Purchase.id.desc()).all()


@router.post("/api/purchases", response_model=PurchaseOut)
def create_purchase(payload: PurchaseIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    supplier = _get_owned_supplier(db, payload.supplier_id, business)
    data = payload.model_dump()
    items_data = data.pop("items")
    component_quantities = data.pop("component_quantities")
    total = sum(round(i["quantity"] * i["rate_paise"] * (1 + i["gst_pct"] / 100)) for i in items_data)
    purchase = Purchase(**data, total_paise=total, business_id=business.id)
    db.add(purchase)
    db.flush()
    for item in items_data:
        amount = round(item["quantity"] * item["rate_paise"])
        db.add(PurchaseItem(purchase_id=purchase.id, amount_paise=amount, **item))

    # The Lateral BIS-category quantity is never hand-typed once this
    # same bill's own product lines are themselves Lateral-category
    # products (ProductCategory.component_category == "lateral") --
    # summing the exact 12mm/16mm variants actually bought here is
    # strictly more accurate than a separately hand-added total, and
    # matches this module's "stock is a derived ledger" rule (see
    # stock_engine.py's own docstring). Left as whatever was typed when
    # this bill has no such product lines at all (e.g. a historical bill
    # entered without using the product rows below).
    lateral_category_ids = {
        row[0] for row in db.query(ProductCategory.id).filter(ProductCategory.component_category == "lateral").all()
    }
    if lateral_category_ids:
        product_ids = {item["product_id"] for item in items_data}
        category_id_by_product_id = dict(
            db.query(Product.id, Product.category_id).filter(Product.id.in_(product_ids)).all()
        )
        lateral_total = sum(
            item["quantity"]
            for item in items_data
            if category_id_by_product_id.get(item["product_id"]) in lateral_category_ids
        )
        if lateral_total:
            component_quantities["lateral"] = lateral_total

    for code, qty in component_quantities.items():
        if code in BIS_CATEGORY_CODES and qty:
            db.add(PurchaseComponentItem(purchase_id=purchase.id, category_code=code, quantity=qty))
    db.commit()
    db.refresh(purchase)
    post_purchase_stock_in(db, purchase)
    return purchase


@router.get("/api/purchases/batches")
def list_batches(product_id: int | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Real, already-recorded batch numbers -- for the Tax Invoice's Batch
    No. picker (app/services/papers.py). Never a free-invented value:
    a batch only shows up here once it's actually been purchased in.
    Optionally scoped to one product; a BOQ row without a linked product
    leaves this off and gets every recorded batch, most recent bill
    first.

    Each entry also carries total_quantity (summed from every
    purchase_items row citing this batch) and allocated_quantity (summed
    from every boq_items row currently citing it, across every filing) so
    remaining_quantity = total - allocated is a real, honestly-derived
    figure -- never a stored/cached one -- rather than a guess at what's
    left. allocated_quantity double-counts a unit until the filing that
    allocated it is actually invoiced (there's no batch-level tracking on
    invoice_items yet), so it's a conservative "at least this much is
    spoken for", not an exact sold count.
    """
    q = db.query(PurchaseItem.batch_no, Purchase.bill_date).join(Purchase, Purchase.id == PurchaseItem.purchase_id)
    q = q.filter(PurchaseItem.batch_no.isnot(None), PurchaseItem.batch_no != "", Purchase.business_id == business.id)
    if product_id:
        q = q.filter(PurchaseItem.product_id == product_id)
    rows = q.order_by(Purchase.bill_date.desc()).all()
    ordered_batches: list[str] = []
    for batch_no, _bill_date in rows:
        if batch_no not in ordered_batches:
            ordered_batches.append(batch_no)

    out = []
    for batch_no in ordered_batches:
        total_q = db.query(PurchaseItem).join(Purchase, Purchase.id == PurchaseItem.purchase_id).filter(
            PurchaseItem.batch_no == batch_no, Purchase.business_id == business.id
        )
        # A BOQ row's own business comes from its SchemeFile, not a
        # direct column (BoqItem is a pure child table -- see
        # app/models/base.py's TenantBase docstring on which tables
        # opted in) -- joined the same way for this one filter instead
        # of adding a column only this query would ever read.
        allocated_q = (
            db.query(BoqItem)
            .join(SchemeFile, SchemeFile.id == BoqItem.scheme_file_id)
            .filter(BoqItem.batch_no == batch_no, SchemeFile.business_id == business.id)
        )
        if product_id:
            total_q = total_q.filter(PurchaseItem.product_id == product_id)
            allocated_q = allocated_q.filter(BoqItem.product_id == product_id)
        total_quantity = sum(i.quantity for i in total_q.all())
        allocated_quantity = sum(i.quantity for i in allocated_q.all())
        out.append(
            {
                "batch_no": batch_no,
                "total_quantity": total_quantity,
                "allocated_quantity": allocated_quantity,
                "remaining_quantity": total_quantity - allocated_quantity,
            }
        )
    return out


@router.get("/api/purchases/annexure-5a")
def annexure_5a(
    company_id: int,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    return ledger.purchase_register(db, business.id, company_id, fy)


@router.get("/api/purchases/annexure-5a/print", response_class=HTMLResponse)
def annexure_5a_print(
    company_id: int,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    return render_purchase_register(
        ledger.purchase_register(db, business.id, company_id, fy),
        settings.shop_name if settings else None,
        settings.address if settings else None,
        settings.gstin if settings else None,
    )


@router.get("/api/purchases/annexure-5a/csv")
def annexure_5a_csv(
    company_id: int,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    reg = ledger.purchase_register(db, business.id, company_id, fy)
    purchase_ids = [b["id"] for m in reg["months"] for b in m["bills"]]
    supplier_names: dict[int, str] = {}
    if purchase_ids:
        for purchase_id, supplier_name in (
            db.query(Purchase.id, Supplier.name)
            .join(Supplier, Purchase.supplier_id == Supplier.id)
            .filter(Purchase.id.in_(purchase_ids))
            .all()
        ):
            supplier_names[purchase_id] = supplier_name
    csv_text = render_purchase_register_csv(reg, supplier_names)
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=purchase_register_{fy}.csv"},
    )


@router.post("/api/purchases/annexure-5a/import")
async def annexure_5a_import(
    company_id: int,
    supplier_id: int,
    file: UploadFile,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Bulk-entry for historical Annexure 5(A) bills, at the
    category-quantity level the register itself tracks -- see
    services/register_csv.py's module docstring for why this stays
    separate from the priced "Add Bill" form. Every imported row shares
    the one `supplier_id` given for the whole batch, since the register
    itself doesn't track supplier per bill and there's no honest way to
    guess one from the CSV. A bill_no already on file for this company +
    financial year is skipped, not duplicated, so re-uploading the same
    file (or one with a few new rows appended) is always safe."""
    supplier = _get_owned_supplier(db, supplier_id, business)
    get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()

    raw = await file.read()
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(400, "Could not read that file as text -- is it really a CSV?")

    try:
        parsed_rows = parse_purchase_import_csv(content)
    except PurchaseCsvError as e:
        raise HTTPException(400, str(e))

    existing_bill_nos = {
        p.bill_no
        for p in db.query(Purchase)
        .filter(
            Purchase.manufacturing_company_id == company_id,
            Purchase.financial_year == fy,
            Purchase.business_id == business.id,
        )
        .all()
    }
    created = 0
    skipped = 0
    for row in parsed_rows:
        if row.bill_no in existing_bill_nos:
            skipped += 1
            continue
        purchase = Purchase(
            business_id=business.id,
            supplier_id=supplier_id,
            manufacturing_company_id=company_id,
            bill_no=row.bill_no,
            bill_date=row.bill_date,
            financial_year=fy,
            total_paise=0,
        )
        db.add(purchase)
        db.flush()
        for code, qty in row.quantities.items():
            db.add(PurchaseComponentItem(purchase_id=purchase.id, category_code=code, quantity=qty))
        existing_bill_nos.add(row.bill_no)
        created += 1
    db.commit()
    return {"created": created, "skipped_duplicates": skipped, "total_rows": len(parsed_rows)}


@router.get("/api/purchases/opening-balance")
def get_opening_balance(
    company_id: int,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    quantities, is_explicit = ledger.get_opening_balances(db, business.id, company_id, fy)
    return {"company_id": company_id, "financial_year": fy, "quantities": quantities, "is_explicit": is_explicit}


@router.put("/api/purchases/opening-balance")
def put_opening_balance(
    payload: OpeningBalancesIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, payload.company_id, business)
    ledger.set_opening_balances(db, business.id, payload.company_id, payload.financial_year, payload.quantities)
    return {"company_id": payload.company_id, "financial_year": payload.financial_year, "quantities": payload.quantities, "is_explicit": True}


@router.get("/api/purchases/gstr-filing")
def get_gstr_filing(
    company_id: int,
    financial_year: str,
    month: int,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, company_id, business)
    row = ledger.get_gstr_filing(db, business.id, company_id, financial_year, month)
    return {
        "company_id": company_id,
        "financial_year": financial_year,
        "month": month,
        "gstr3b_filed_on": row.gstr3b_filed_on if row else None,
        "gstr1_filed_on": row.gstr1_filed_on if row else None,
    }


@router.put("/api/purchases/gstr-filing")
def put_gstr_filing(
    payload: GstrFilingIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    get_owned_company(db, payload.company_id, business)
    row = ledger.set_gstr_filing(
        db, business.id, payload.company_id, payload.financial_year, payload.month, payload.gstr3b_filed_on, payload.gstr1_filed_on
    )
    return {
        "company_id": row.manufacturing_company_id,
        "financial_year": row.financial_year,
        "month": row.month,
        "gstr3b_filed_on": row.gstr3b_filed_on,
        "gstr1_filed_on": row.gstr1_filed_on,
    }
