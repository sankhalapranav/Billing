from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    BoqItem,
    Business,
    Farmer,
    Invoice,
    InvoiceItem,
    LandParcel,
    Quotation,
    QuotationItem,
    Scheme,
    SchemeFile,
    SchemeSubsidyRate,
    Settings,
)
from app.schemas import QuotationIn, QuotationItemIn, QuotationOut
from app.services import pipe_lookup
from app.services.catalog_lookup import find_lateral_product, find_product
from app.services.conflict import check_not_modified_since
from app.services.district_restriction import require_district_authorized_for_filing
from app.services.lateral_rule import enforce_lateral_size
from app.services.ledger import current_financial_year
from app.services.numbering import allocate_numbered_row, next_invoice_number, next_quotation_number, next_scheme_file_number
from app.services.quotation_engine import LineItem, compute_totals
from app.services.status_pipeline import stages_for_scheme_code
from app.services.subsidy_cost_limit import indicative_cost_paise as lookup_indicative_cost
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/quotations", tags=["quotations"])


def _get_owned_quotation(db: Session, quotation_id: int, business: Business) -> Quotation:
    quotation = db.get(Quotation, quotation_id)
    if not quotation or quotation.business_id != business.id:
        raise HTTPException(404, "Quotation not found")
    return quotation


def _recompute_and_save(quotation: Quotation, db: Session) -> None:
    line_items = [LineItem(quantity=i.quantity, rate_paise=i.rate_paise) for i in quotation.items]
    indicative_cost = lookup_indicative_cost(quotation.area_ha, quotation.spacing_label)
    totals = compute_totals(
        line_items,
        quotation.cgst_pct,
        quotation.sgst_pct,
        quotation.subsidy_pct,
        quotation.file_expense_paise,
        indicative_cost_paise=indicative_cost,
    )
    quotation.subtotal_paise = totals.subtotal_paise
    quotation.cgst_paise = totals.cgst_paise
    quotation.sgst_paise = totals.sgst_paise
    quotation.grand_total_paise = totals.grand_total_paise
    quotation.subsidy_paise = totals.subsidy_paise
    quotation.farmer_payable_paise = totals.farmer_payable_paise
    quotation.indicative_cost_paise = indicative_cost
    quotation.subsidy_capped = totals.subsidy_capped
    for item in quotation.items:
        item.amount_paise = round(item.quantity * item.rate_paise)
    db.commit()
    db.refresh(quotation)


@router.get("", response_model=list[QuotationOut])
def list_quotations(
    search: str | None = None,
    status: str | None = None,
    scheme_file_id: int | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(Quotation).filter(Quotation.business_id == business.id)
    if status:
        q = q.filter(Quotation.status == status)
    if scheme_file_id:
        q = q.filter(Quotation.scheme_file_id == scheme_file_id)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == Quotation.farmer_id).filter(
            or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like), Quotation.quotation_number.ilike(like))
        )
    return q.order_by(Quotation.id.desc()).all()


@router.post("", response_model=QuotationOut)
def create_quotation(payload: QuotationIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    farmer = db.get(Farmer, payload.farmer_id)
    if not farmer or farmer.business_id != business.id:
        raise HTTPException(404, "Farmer not found")
    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    fy = current_financial_year()
    prefix = settings.quotation_prefix if settings else "QUO"

    data = payload.model_dump()
    items_data = data.pop("items")
    data["lateral_size"] = enforce_lateral_size(data.get("area_ha"), data.get("lateral_size"))

    def _build(number: str) -> Quotation:
        q = Quotation(
            **data,
            business_id=business.id,
            quotation_number=number,
            status="open",
            expires_at=(datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
        )
        db.add(q)
        return q

    quotation = allocate_numbered_row(db, lambda db: next_quotation_number(db, business.id, prefix, fy), _build)
    for i, item in enumerate(items_data):
        item.setdefault("sort_order", i)
        db.add(QuotationItem(quotation_id=quotation.id, amount_paise=0, **item))
    db.commit()
    db.refresh(quotation)
    _recompute_and_save(quotation, db)
    return quotation


@router.get("/materials-by-area", response_model=list[QuotationItemIn])
def materials_by_area(
    area_ha: float,
    lateral_spacing: str,
    lateral_size: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """The Quick Quotation flow's own material list -- the same dealer
    Area(ha) reference table `boq.py::from_area_lookup` uses, but returned
    as ready-to-save quotation line items directly, since a Quick
    Quotation has no scheme file to attach a BOQ to. Registered before
    GET /{quotation_id} so "materials-by-area" is never swallowed as a
    (non-numeric, so 422) quotation id."""
    try:
        result = pipe_lookup.lookup(area_ha, lateral_spacing)
    except ValueError as e:
        raise HTTPException(400, str(e))

    items: list[QuotationItemIn] = []
    sort_order = 0
    for size_mm, length_m in result.pipe_lengths_m.items():
        if length_m <= 0:
            continue
        size_spec = f"{size_mm} X 4 KG"
        product = find_product(db, business.id, "Pipe", size_spec)
        items.append(
            QuotationItemIn(
                product_id=product.id if product else None,
                description=f"Main / Sub Main Line - {size_spec}",
                quantity=length_m,
                unit="m",
                rate_paise=product.default_rate_paise if product else 0,
                sort_order=sort_order,
            )
        )
        sort_order += 1

    # Auto-linked only once a lateral diameter is actually given -- same
    # reasoning as boq.py's own from-area-lookup: the table only names a
    # lateral *spacing* (e.g. "1.20 x 0.60") on its own, which has no
    # honest correspondence to a lateral product's own dripper-class size
    # in the catalog.
    lateral_product = find_lateral_product(db, business.id, lateral_size) if lateral_size else None
    items.append(
        QuotationItemIn(
            product_id=lateral_product.id if lateral_product else None,
            description=f"Lateral - Spacing {result.lateral_spacing_label.replace('x', ' x ')} m"
            + (f" ({lateral_product.size_spec})" if lateral_product else ""),
            quantity=result.lateral_length_m,
            unit="m",
            rate_paise=lateral_product.default_rate_paise if lateral_product else 0,
            sort_order=sort_order,
        )
    )
    sort_order += 1

    for valve in result.control_valves:
        product = find_product(db, business.id, "Control Ball Valve", valve.size_mm)
        items.append(
            QuotationItemIn(
                product_id=product.id if product else None,
                description=f"Control Ball Valve - {valve.size_mm}",
                quantity=valve.count,
                unit="No.",
                rate_paise=product.default_rate_paise if product else 0,
                sort_order=sort_order,
            )
        )
        sort_order += 1

    if result.flush_valve:
        product = find_product(db, business.id, "Flush Valve", result.flush_valve.size_mm)
        items.append(
            QuotationItemIn(
                product_id=product.id if product else None,
                description=f"Flush Valve - {result.flush_valve.size_mm}",
                quantity=result.flush_valve.count,
                unit="No.",
                rate_paise=product.default_rate_paise if product else 0,
                sort_order=sort_order,
            )
        )

    return items


@router.get("/{quotation_id}", response_model=QuotationOut)
def get_quotation(quotation_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_quotation(db, quotation_id, business)


@router.put("/{quotation_id}", response_model=QuotationOut)
def update_quotation(
    quotation_id: int,
    payload: QuotationIn,
    expected_updated_at: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    quotation = _get_owned_quotation(db, quotation_id, business)
    check_not_modified_since(
        quotation.updated_at, expected_updated_at, QuotationOut.model_validate(quotation).model_dump(mode="json")
    )
    data = payload.model_dump()
    items_data = data.pop("items")
    data["lateral_size"] = enforce_lateral_size(data.get("area_ha"), data.get("lateral_size"))
    for k, v in data.items():
        setattr(quotation, k, v)
    quotation.items.clear()
    db.flush()
    for i, item in enumerate(items_data):
        item.setdefault("sort_order", i)
        db.add(QuotationItem(quotation_id=quotation.id, amount_paise=0, **item))
    db.commit()
    db.refresh(quotation)
    _recompute_and_save(quotation, db)
    return quotation


@router.get("/{quotation_id}/print", response_class=HTMLResponse)
def print_quotation(quotation_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    quotation = _get_owned_quotation(db, quotation_id, business)
    from app.services.print_templates import render_quotation

    return render_quotation(quotation, db)


@router.post("/{quotation_id}/convert-to-invoice")
def convert_to_invoice(quotation_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    quotation = _get_owned_quotation(db, quotation_id, business)
    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    fy = current_financial_year()
    prefix = settings.invoice_prefix if settings else "PSH"

    def _build(number: str) -> Invoice:
        inv = Invoice(
            quotation_id=quotation.id,
            business_id=business.id,
            scheme_file_id=quotation.scheme_file_id,
            farmer_id=quotation.farmer_id,
            manufacturing_company_id=quotation.manufacturing_company_id,
            invoice_number=number,
            date=datetime.now().date().isoformat(),
            subtotal_paise=quotation.subtotal_paise,
            cgst_paise=quotation.cgst_paise,
            sgst_paise=quotation.sgst_paise,
            total_paise=quotation.grand_total_paise,
            paid_paise=0,
            balance_paise=quotation.grand_total_paise,
            status="unpaid",
        )
        db.add(inv)
        return inv

    invoice = allocate_numbered_row(db, lambda db: next_invoice_number(db, business.id, prefix, fy), _build)
    for item in quotation.items:
        db.add(
            InvoiceItem(
                invoice_id=invoice.id,
                product_id=item.product_id,
                description=item.description,
                quantity=item.quantity,
                unit=item.unit,
                rate_paise=item.rate_paise,
                amount_paise=item.amount_paise,
                cml_no=item.cml_no,
                section=item.section,
            )
        )
    quotation.status = "billed"

    # Auto-advance the filing's own status pipeline to tax_invoice_issued
    # -- unlike Set Installed (never inferred from a Delivery Challan),
    # this one event has an exact, unambiguous trigger, so it doesn't need
    # a separate manual click. Silently skipped (not an error) if the
    # file isn't actually at the stage right before it in its scheme's
    # sequence -- an invoice created out of the normal order still gets
    # created, it just doesn't fib about the pipeline position.
    if quotation.scheme_file_id:
        scheme_file = db.get(SchemeFile, quotation.scheme_file_id)
        if scheme_file:
            scheme = db.get(Scheme, scheme_file.scheme_id)
            stages = stages_for_scheme_code(scheme.code if scheme else None)
            if "tax_invoice_issued" in stages:
                current_index = stages.index(scheme_file.status) if scheme_file.status in stages else -1
                if stages.index("tax_invoice_issued") == current_index + 1:
                    scheme_file.status = "tax_invoice_issued"
                    scheme_file.tax_invoice_issued_date = datetime.now(timezone.utc).date().isoformat()
                    scheme_file.last_saved_at = datetime.now(timezone.utc).isoformat()

    from app.services.stock_engine import post_invoice_stock_out

    db.commit()
    db.refresh(invoice)
    post_invoice_stock_out(db, invoice)
    return {"invoice_id": invoice.id, "invoice_number": invoice.invoice_number}


@router.post("/{quotation_id}/convert-to-filing")
def convert_to_filing(quotation_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """The quotation-first workflow: a quotation is drafted standalone
    (no SchemeFile/LandParcel needed yet) at intake, and only once the
    farmer actually confirms does this turn it into a real filing --
    finding-or-creating the LandParcel from the quotation's own land
    fields and carrying the farmer/scheme/area/lateral size/items
    forward, never asking for any of it a second time. Idempotent: an
    already-converted quotation just returns the filing it already made,
    so opening/editing a converted quotation again (or double-clicking
    the button) never creates a second filing."""
    quotation = _get_owned_quotation(db, quotation_id, business)
    if quotation.scheme_file_id:
        return {"scheme_file_id": quotation.scheme_file_id, "already_converted": True}
    if not quotation.scheme_id:
        raise HTTPException(400, "Pick a scheme on the quotation before converting it to a filing.")

    scheme = db.get(Scheme, quotation.scheme_id)
    if not scheme:
        raise HTTPException(404, "Scheme not found")

    require_district_authorized_for_filing(db, business, quotation.land_district_id)

    land_parcel = None
    if quotation.land_village_id or quotation.survey_gat_no:
        land_parcel = (
            db.query(LandParcel)
            .filter(
                LandParcel.farmer_id == quotation.farmer_id,
                LandParcel.village_id == quotation.land_village_id,
                LandParcel.survey_gat_no == quotation.survey_gat_no,
            )
            .first()
        )
        if not land_parcel:
            land_parcel = LandParcel(
                farmer_id=quotation.farmer_id,
                business_id=business.id,
                district_id=quotation.land_district_id,
                taluka_id=quotation.land_taluka_id,
                village_id=quotation.land_village_id,
                survey_gat_no=quotation.survey_gat_no,
                area_712_ha=quotation.land_area_ha,
            )
            db.add(land_parcel)
            db.flush()

    year = datetime.now().year
    file_number = next_scheme_file_number(db, business.id, scheme.code, year)
    active_rate = (
        db.query(SchemeSubsidyRate)
        .filter(SchemeSubsidyRate.scheme_id == scheme.id, SchemeSubsidyRate.is_active.is_(True))
        .order_by(SchemeSubsidyRate.effective_from.desc())
        .first()
    )

    scheme_file = SchemeFile(
        farmer_id=quotation.farmer_id,
        business_id=business.id,
        land_parcel_id=land_parcel.id if land_parcel else None,
        scheme_id=scheme.id,
        crop_id=quotation.crop_id,
        irrigation_area_ha=quotation.area_ha,
        lateral_size=quotation.lateral_size,
        irrigation_set_type=quotation.irrigation_set_type,
        file_number=file_number,
        financial_year=f"{year}-{str(year + 1)[-2:]}",
        subsidy_rate_id=active_rate.id if active_rate else None,
        last_saved_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(scheme_file)
    db.flush()

    # Carries the already-quoted material list straight into the BOQ --
    # the shop never re-enters what was already agreed with the farmer.
    for i, item in enumerate(quotation.items):
        db.add(
            BoqItem(
                scheme_file_id=scheme_file.id,
                product_id=item.product_id,
                name=item.description,
                quantity=item.quantity,
                unit=item.unit,
                rate_paise=item.rate_paise,
                amount_paise=item.amount_paise,
                section="fixed_cost",
                sort_order=i,
            )
        )

    quotation.scheme_file_id = scheme_file.id
    db.commit()
    db.refresh(scheme_file)
    return {"scheme_file_id": scheme_file.id, "already_converted": False}
