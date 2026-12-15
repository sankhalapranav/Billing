import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, Farmer, Invoice, Purchase, PurchaseItem, Quotation, Scheme, SchemeFile, Settings, Supplier, Village, Voucher
from app.services.reports_print import render_tabular_report
from app.services.tally_export import render_tally_export
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _csv_response(rows: list[dict], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def _apply_date_range(query, date_column, date_from: str | None, date_to: str | None):
    """Both bounds are inclusive ISO date strings (YYYY-MM-DD) -- plain
    lexicographic comparison matches chronological order for that format,
    the same convention app/services/ledger.py already uses for its own
    date-range filtering."""
    if date_from:
        query = query.filter(date_column >= date_from)
    if date_to:
        query = query.filter(date_column <= date_to)
    return query


@router.get("/sales")
def sales_report(
    date_from: str | None = None,
    date_to: str | None = None,
    format: str = "json",
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = _apply_date_range(db.query(Invoice).filter(Invoice.business_id == business.id), Invoice.date, date_from, date_to)
    invoices = q.order_by(Invoice.date).all()
    rows = []
    for i in invoices:
        farmer = db.get(Farmer, i.farmer_id)
        rows.append(
            {
                "invoice_number": i.invoice_number,
                "date": i.date,
                "farmer_name": farmer.name if farmer else "",
                "total_rupees": i.total_paise / 100,
            }
        )
    if format == "csv":
        return _csv_response(rows, "sales_report.csv")
    if format == "print":
        columns = [
            ("invoice_number", "Invoice No."),
            ("date", "Date"),
            ("farmer_name", "Farmer"),
            ("total_rupees", "Total ₹"),
        ]
        return HTMLResponse(render_tabular_report("Sales Report", rows, columns, date_from, date_to))
    return rows


@router.get("/purchase")
def purchase_report(
    date_from: str | None = None,
    date_to: str | None = None,
    format: str = "json",
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = _apply_date_range(db.query(Purchase).filter(Purchase.business_id == business.id), Purchase.bill_date, date_from, date_to)
    purchases = q.order_by(Purchase.bill_date).all()
    rows = []
    for p in purchases:
        supplier = db.get(Supplier, p.supplier_id)
        rows.append(
            {
                "bill_no": p.bill_no,
                "bill_date": p.bill_date,
                "supplier_name": supplier.name if supplier else "",
                "total_rupees": p.total_paise / 100,
            }
        )
    if format == "csv":
        return _csv_response(rows, "purchase_report.csv")
    if format == "print":
        columns = [
            ("bill_no", "Bill No."),
            ("bill_date", "Date"),
            ("supplier_name", "Supplier"),
            ("total_rupees", "Total ₹"),
        ]
        return HTMLResponse(render_tabular_report("Purchase Report", rows, columns, date_from, date_to))
    return rows


@router.get("/farmers")
def farmers_report(
    village_id: int | None = None,
    format: str = "json",
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(Farmer).filter(Farmer.business_id == business.id)
    if village_id:
        q = q.filter(Farmer.village_id == village_id)
    farmers = q.all()
    rows = []
    for f in farmers:
        village = db.get(Village, f.village_id) if f.village_id else None
        rows.append({"name": f.name, "mobile": f.mobile, "village": village.name_en if village else ""})
    if format == "csv":
        return _csv_response(rows, "farmers_report.csv")
    if format == "print":
        columns = [("name", "Name"), ("mobile", "Mobile"), ("village", "Village")]
        return HTMLResponse(render_tabular_report("Farmers Report", rows, columns))
    return rows


@router.get("/quotations")
def quotations_report(
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    format: str = "json",
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(Quotation).filter(Quotation.business_id == business.id)
    if status:
        q = q.filter(Quotation.status == status)
    q = _apply_date_range(q, Quotation.date, date_from, date_to)
    rows = [
        {
            "quotation_number": qt.quotation_number,
            "date": qt.date,
            "status": qt.status,
            "grand_total_rupees": qt.grand_total_paise / 100,
        }
        for qt in q.all()
    ]
    if format == "csv":
        return _csv_response(rows, "quotations_report.csv")
    if format == "print":
        columns = [
            ("quotation_number", "Quotation No."),
            ("date", "Date"),
            ("status", "Status"),
            ("grand_total_rupees", "Grand Total ₹"),
        ]
        return HTMLResponse(render_tabular_report("Quotations Report", rows, columns, date_from, date_to))
    return rows


@router.get("/stock")
def stock_report(format: str = "json", db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    from app.routers.stock import current_stock

    rows = current_stock(db, business)
    if format == "csv":
        return _csv_response(rows, "stock_report.csv")
    if format == "print":
        columns = [
            ("category", "Category"),
            ("size_spec", "Size"),
            ("unit", "Unit"),
            ("balance", "Balance"),
        ]
        return HTMLResponse(render_tabular_report("Stock Report", rows, columns))
    return rows


@router.get("/scheme")
def scheme_report(scheme_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    from app.routers.schemes import dashboard

    return dashboard(scheme_id, db, business)


@router.get("/gst-summary")
def gst_summary(
    date_from: str | None = None,
    date_to: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Output GST (from Invoices -- already split CGST/SGST at creation
    time) against Input GST / ITC (from PurchaseItem, which only stores
    a combined gst_pct per line -- split evenly into CGST/SGST the same
    way Quotation/Invoice already assume an equal intra-state split).
    Net payable = output - input, floored at the real possibility of a
    negative figure (an ITC carry-forward), which is a true value, not
    an error state."""
    invoices = _apply_date_range(
        db.query(Invoice).filter(Invoice.business_id == business.id), Invoice.date, date_from, date_to
    ).all()
    output_taxable_paise = sum(i.subtotal_paise for i in invoices)
    output_cgst_paise = sum(i.cgst_paise for i in invoices)
    output_sgst_paise = sum(i.sgst_paise for i in invoices)

    purchases = _apply_date_range(
        db.query(Purchase).filter(Purchase.business_id == business.id), Purchase.bill_date, date_from, date_to
    ).all()
    purchase_ids = [p.id for p in purchases]
    input_taxable_paise = 0
    input_gst_paise = 0
    if purchase_ids:
        for amount_paise, gst_pct in db.query(PurchaseItem.amount_paise, PurchaseItem.gst_pct).filter(
            PurchaseItem.purchase_id.in_(purchase_ids)
        ):
            input_taxable_paise += amount_paise
            input_gst_paise += round(amount_paise * gst_pct / 100)
    input_cgst_paise = round(input_gst_paise / 2)
    input_sgst_paise = input_gst_paise - input_cgst_paise

    output_total_paise = output_cgst_paise + output_sgst_paise
    input_total_paise = input_cgst_paise + input_sgst_paise

    return {
        "date_from": date_from,
        "date_to": date_to,
        "output": {
            "taxable_value_paise": output_taxable_paise,
            "cgst_paise": output_cgst_paise,
            "sgst_paise": output_sgst_paise,
            "total_gst_paise": output_total_paise,
            "invoice_count": len(invoices),
        },
        "input": {
            "taxable_value_paise": input_taxable_paise,
            "cgst_paise": input_cgst_paise,
            "sgst_paise": input_sgst_paise,
            "total_gst_paise": input_total_paise,
            "purchase_count": len(purchases),
        },
        "net_payable_paise": output_total_paise - input_total_paise,
    }


@router.get("/subsidy-receivable")
def subsidy_receivable_report(
    scheme_id: int | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Brief §5.7's "separate farmer receivable from government subsidy
    receivable" -- the underlying data was already structurally separate
    (subsidy_claimed_amount_paise/subsidy_received_amount_paise live only
    on SchemeFile, never touch Payment/Invoice/the farmer ledger), but
    nothing surfaced it as its own tracked total until now. "Pending" is
    claimed-but-not-yet-received, the actual number a shop owner is
    chasing the government for -- not an estimate, since it's only ever
    computed from rupee amounts someone already recorded as claimed."""
    q = db.query(SchemeFile).filter(SchemeFile.business_id == business.id)
    if scheme_id:
        q = q.filter(SchemeFile.scheme_id == scheme_id)
    files = q.all()

    by_scheme: dict[int, dict] = {}
    total_claimed = 0
    total_received = 0
    for f in files:
        claimed = f.subsidy_claimed_amount_paise or 0
        received = f.subsidy_received_amount_paise or 0
        if not claimed and not received:
            continue
        total_claimed += claimed
        total_received += received
        bucket = by_scheme.setdefault(f.scheme_id, {"scheme_id": f.scheme_id, "claimed_paise": 0, "received_paise": 0, "file_count": 0})
        bucket["claimed_paise"] += claimed
        bucket["received_paise"] += received
        bucket["file_count"] += 1

    scheme_names = {s.id: s.name_en for s in db.query(Scheme.id, Scheme.name_en)}
    by_scheme_rows = [
        {**v, "scheme_name": scheme_names.get(k, str(k)), "pending_paise": v["claimed_paise"] - v["received_paise"]}
        for k, v in by_scheme.items()
    ]

    return {
        "total_claimed_paise": total_claimed,
        "total_received_paise": total_received,
        "total_pending_paise": total_claimed - total_received,
        "by_scheme": by_scheme_rows,
    }


@router.get("/tally-export")
def tally_export(
    date_from: str | None = None,
    date_to: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    invoices = (
        _apply_date_range(db.query(Invoice).filter(Invoice.business_id == business.id), Invoice.date, date_from, date_to)
        .order_by(Invoice.date)
        .all()
    )
    farmers = {f.id: f.name for f in db.query(Farmer).filter(Farmer.business_id == business.id).all()}
    invoices_with_farmer = [(i, farmers.get(i.farmer_id, "Unknown Farmer")) for i in invoices]

    purchases = (
        _apply_date_range(db.query(Purchase).filter(Purchase.business_id == business.id), Purchase.bill_date, date_from, date_to)
        .order_by(Purchase.bill_date)
        .all()
    )
    suppliers = {s.id: s.name for s in db.query(Supplier).filter(Supplier.business_id == business.id).all()}
    purchases_with_supplier_and_gst = []
    for p in purchases:
        taxable_paise = 0
        gst_paise = 0
        for amount_paise, gst_pct in db.query(PurchaseItem.amount_paise, PurchaseItem.gst_pct).filter(
            PurchaseItem.purchase_id == p.id
        ):
            taxable_paise += amount_paise
            gst_paise += round(amount_paise * gst_pct / 100)
        cgst_paise = round(gst_paise / 2)
        sgst_paise = gst_paise - cgst_paise
        purchases_with_supplier_and_gst.append((p, suppliers.get(p.supplier_id, "Unknown Supplier"), taxable_paise, cgst_paise, sgst_paise))

    vouchers = (
        _apply_date_range(db.query(Voucher).filter(Voucher.business_id == business.id), Voucher.date, date_from, date_to)
        .order_by(Voucher.date)
        .all()
    )

    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    company_name = (settings.shop_name if settings else "") or "Pushkar Irrigation"

    xml = render_tally_export(invoices_with_farmer, purchases_with_supplier_and_gst, vouchers, company_name)
    return StreamingResponse(
        iter([xml]),
        media_type="application/xml",
        headers={"Content-Disposition": f"attachment; filename=tally-export-{date_from or 'all'}-{date_to or 'all'}.xml"},
    )


@router.get("/design-materials")
def design_materials_report(design_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    from app.models import BoqItem, SchemeFile

    items = (
        db.query(BoqItem)
        .join(SchemeFile, SchemeFile.id == BoqItem.scheme_file_id)
        .filter(BoqItem.design_id == design_id, SchemeFile.business_id == business.id)
        .all()
    )
    return [
        {"name": i.name, "quantity": i.quantity, "unit": i.unit, "amount_rupees": i.amount_paise / 100}
        for i in items
    ]
