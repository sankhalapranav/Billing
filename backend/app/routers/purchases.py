from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BoqItem, Purchase, PurchaseComponentItem, PurchaseItem, Settings, Supplier
from app.schemas import (
    GstrFilingIn,
    OpeningBalancesIn,
    PurchaseIn,
    PurchaseOut,
    SupplierIn,
    SupplierOut,
)
from app.services import ledger
from app.services.bis_categories import BIS_CATEGORY_CODES
from app.services.register_csv import PurchaseCsvError, parse_purchase_import_csv, render_purchase_register_csv
from app.services.register_print import render_purchase_register
from app.services.stock_engine import post_purchase_stock_in

router = APIRouter(tags=["purchases"])
suppliers_router = APIRouter(prefix="/api/suppliers", tags=["suppliers"])


@suppliers_router.get("", response_model=list[SupplierOut])
def list_suppliers(search: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Supplier)
    if search:
        q = q.filter(Supplier.name.ilike(f"%{search}%"))
    return q.order_by(Supplier.name).all()


@suppliers_router.post("", response_model=SupplierOut)
def create_supplier(payload: SupplierIn, db: Session = Depends(get_db)):
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.get("/api/purchases", response_model=list[PurchaseOut])
def list_purchases(financial_year: str | None = None, company_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(Purchase)
    if financial_year:
        q = q.filter(Purchase.financial_year == financial_year)
    if company_id:
        q = q.filter(Purchase.manufacturing_company_id == company_id)
    return q.order_by(Purchase.id.desc()).all()


@router.post("/api/purchases", response_model=PurchaseOut)
def create_purchase(payload: PurchaseIn, db: Session = Depends(get_db)):
    supplier = db.get(Supplier, payload.supplier_id)
    if not supplier:
        raise HTTPException(404, "Supplier not found")
    data = payload.model_dump()
    items_data = data.pop("items")
    component_quantities = data.pop("component_quantities")
    total = sum(round(i["quantity"] * i["rate_paise"] * (1 + i["gst_pct"] / 100)) for i in items_data)
    purchase = Purchase(**data, total_paise=total)
    db.add(purchase)
    db.flush()
    for item in items_data:
        amount = round(item["quantity"] * item["rate_paise"])
        db.add(PurchaseItem(purchase_id=purchase.id, amount_paise=amount, **item))
    for code, qty in component_quantities.items():
        if code in BIS_CATEGORY_CODES and qty:
            db.add(PurchaseComponentItem(purchase_id=purchase.id, category_code=code, quantity=qty))
    db.commit()
    db.refresh(purchase)
    post_purchase_stock_in(db, purchase)
    return purchase


@router.get("/api/purchases/batches")
def list_batches(product_id: int | None = None, db: Session = Depends(get_db)):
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
    q = q.filter(PurchaseItem.batch_no.isnot(None), PurchaseItem.batch_no != "")
    if product_id:
        q = q.filter(PurchaseItem.product_id == product_id)
    rows = q.order_by(Purchase.bill_date.desc()).all()
    ordered_batches: list[str] = []
    for batch_no, _bill_date in rows:
        if batch_no not in ordered_batches:
            ordered_batches.append(batch_no)

    out = []
    for batch_no in ordered_batches:
        total_q = db.query(PurchaseItem).filter(PurchaseItem.batch_no == batch_no)
        allocated_q = db.query(BoqItem).filter(BoqItem.batch_no == batch_no)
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
def annexure_5a(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return ledger.purchase_register(db, company_id, fy)


@router.get("/api/purchases/annexure-5a/print", response_class=HTMLResponse)
def annexure_5a_print(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    settings = db.query(Settings).first()
    return render_purchase_register(
        ledger.purchase_register(db, company_id, fy),
        settings.shop_name if settings else None,
        settings.address if settings else None,
        settings.gstin if settings else None,
    )


@router.get("/api/purchases/annexure-5a/csv")
def annexure_5a_csv(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    reg = ledger.purchase_register(db, company_id, fy)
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
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(404, "Supplier not found")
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
        .filter(Purchase.manufacturing_company_id == company_id, Purchase.financial_year == fy)
        .all()
    }
    created = 0
    skipped = 0
    for row in parsed_rows:
        if row.bill_no in existing_bill_nos:
            skipped += 1
            continue
        purchase = Purchase(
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
def get_opening_balance(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    quantities, is_explicit = ledger.get_opening_balances(db, company_id, fy)
    return {"company_id": company_id, "financial_year": fy, "quantities": quantities, "is_explicit": is_explicit}


@router.put("/api/purchases/opening-balance")
def put_opening_balance(payload: OpeningBalancesIn, db: Session = Depends(get_db)):
    ledger.set_opening_balances(db, payload.company_id, payload.financial_year, payload.quantities)
    return {"company_id": payload.company_id, "financial_year": payload.financial_year, "quantities": payload.quantities, "is_explicit": True}


@router.get("/api/purchases/gstr-filing")
def get_gstr_filing(company_id: int, financial_year: str, month: int, db: Session = Depends(get_db)):
    row = ledger.get_gstr_filing(db, company_id, financial_year, month)
    return {
        "company_id": company_id,
        "financial_year": financial_year,
        "month": month,
        "gstr3b_filed_on": row.gstr3b_filed_on if row else None,
        "gstr1_filed_on": row.gstr1_filed_on if row else None,
    }


@router.put("/api/purchases/gstr-filing")
def put_gstr_filing(payload: GstrFilingIn, db: Session = Depends(get_db)):
    row = ledger.set_gstr_filing(
        db, payload.company_id, payload.financial_year, payload.month, payload.gstr3b_filed_on, payload.gstr1_filed_on
    )
    return {
        "company_id": row.manufacturing_company_id,
        "financial_year": row.financial_year,
        "month": row.month,
        "gstr3b_filed_on": row.gstr3b_filed_on,
        "gstr1_filed_on": row.gstr1_filed_on,
    }
