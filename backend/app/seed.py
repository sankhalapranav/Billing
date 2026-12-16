"""Idempotent seed data: generic dealer-agnostic app defaults (no real
shop identity -- see `_seed_settings`), the full Maharashtra location
master (districts/talukas/villages, see `_seed_locations`), product
catalog (confirmed against REFERENCE_ANALYSIS.md §6/§7), schemes with
versioned subsidy rates, and government record links.
"""
from __future__ import annotations

import csv
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import (
    Crop,
    District,
    GovtRecordLink,
    ManufacturerMasterEntry,
    Product,
    ProductCategory,
    QuotationSettings,
    RequiredDocumentType,
    Scheme,
    SchemeSettings,
    SchemeSubsidyRate,
    Settings,
    Taluka,
    User,
    Village,
)
from app.services.auth import hash_password
from app.services.ledger import current_financial_year


def _get_or_create(db: Session, model, defaults: dict | None = None, **kwargs):
    instance = db.query(model).filter_by(**kwargs).first()
    if instance:
        return instance, False
    params = {**kwargs, **(defaults or {})}
    instance = model(**params)
    db.add(instance)
    db.flush()
    return instance, True


def seed(db: Session) -> None:
    _seed_settings(db)
    _seed_quotation_settings(db)
    _seed_locations(db)
    _seed_manufacturer_master(db)
    _seed_crops(db)
    # No manufacturing companies are seeded (used to be "Jain Irrigation" /
    # "Finolex Plasson") -- same reasoning as the blank shop identity in
    # _seed_settings: this app ships to other dealers, and a fresh install
    # printing someone else's real brand names on quotations/Annexures
    # until the new owner notices and replaces them is exactly the kind of
    # "looks like it belongs to a different business" problem that empty
    # defaults avoid. Manufacturing Companies (Settings -> Manufacturing
    # Companies) already has a full add/edit UI for the dealer's own real
    # suppliers -- nothing about the app depends on any company existing
    # ahead of time, a scheme file just has no company linked until one is.
    _seed_govt_links(db)
    _seed_schemes(db)
    _seed_catalog(db)
    _seed_required_documents(db)
    _seed_admin_user(db)
    db.commit()


def _seed_quotation_settings(db: Session) -> None:
    """Generic GST-split defaults only (matching the model's own column
    defaults) -- no default crop/spacing seeded here, same reasoning as
    Scheme Settings' blank jurisdiction_town: this app ships to other
    dealers who don't all plant the same crop at the same spacing, so a
    seeded "कापूस"/"1.20 x 0.60 m" default would be this shop's own
    original reference data leaking into every other install."""
    if db.query(QuotationSettings).first():
        return
    db.add(QuotationSettings(default_cgst_pct=2.5, default_sgst_pct=2.5, default_file_expense_paise=0))


def _seed_admin_user(db: Session) -> None:
    # A starter account so the app is usable immediately after setup --
    # never a real credential, and the login page/README both say so.
    # Only created once; changing it afterwards goes through
    # Settings -> Account (PUT /api/auth/change-password), never reset
    # here so a shop's own chosen password is never silently overwritten.
    if db.query(User).count() == 0:
        db.add(
            User(
                username="admin",
                name="Shop Owner",
                password_hash=hash_password("admin123"),
                role="owner",
            )
        )
        db.flush()

    # Runs every startup, not gated on "no users yet" -- an install that
    # already existed before is_superadmin was added gets the same
    # column-add + False-for-everyone backfill run_light_migrations gives
    # every new column (app/db.py's own docstring), which would leave
    # even this seeded admin account without manufacturer-request review
    # access on an upgrade. The manufacturer-request review queue
    # (app/routers/manufacturer_requests.py) needs at least one reviewer
    # to exist, and this is the one account every install already has.
    admin = db.query(User).filter(User.username == "admin").first()
    if admin and not admin.is_superadmin:
        admin.is_superadmin = True


def _seed_settings(db: Session) -> None:
    """Deliberately blank shop identity: this app is distributed to other
    dealers, each running it for their own shop, not just the one it was
    originally built for -- shipping a real business's name/mobile/address
    as the seeded default would mean every new install starts out
    printing someone else's shop details on its papers until the new
    owner notices and changes them. `shop_name` empty is also what the
    frontend's setup banner (`layout/SetupBanner.tsx`) checks to prompt a
    first-run "fill in your shop details" nudge. Only the generic,
    dealer-agnostic defaults (standard GST split, financial year
    starting April, `ui_language`) are worth seeding for everyone."""
    if db.query(Settings).first():
        return
    db.add(
        Settings(
            shop_name="",
            mobile=None,
            address=None,
            gstin=None,
            default_cgst_pct=6.0,
            default_sgst_pct=6.0,
            fy_start_month=4,
            invoice_prefix="INV",
            ui_language="mr",
        )
    )


_DATA_DIR = Path(__file__).resolve().parent / "data"


def _read_csv(name: str) -> list[dict]:
    with (_DATA_DIR / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _csv_row_count(name: str) -> int:
    """A line count, not a full CSV parse -- cheap enough to run on every
    app start (unlike `_read_csv`, which builds ~44,600 dicts) so the
    seed guard below can compare against the dataset's *actual* current
    size instead of a hardcoded number that silently drifts out of date
    whenever the CSV itself is updated."""
    with (_DATA_DIR / name).open(encoding="utf-8") as f:
        return sum(1 for _ in f) - 1  # minus the header row


def _seed_locations(db: Session) -> None:
    """All 36 Maharashtra districts, all ~355 talukas and all ~44,880
    villages, sourced from `app/data/mh_{districts,talukas,villages}.csv`
    -- a real government dataset (India's Local Government Directory,
    mirrored as CSV under the Government Open Data License – India at
    github.com/planemad/india-local-government-directory, itself sourced
    from lgdirectory.gov.in), not a hand-typed subset and not a guess.
    Village Marathi names come straight from that dataset's own local-name
    column. District Marathi names are this project's own already-verified
    spellings (including the 2023/2024 renames: Aurangabad -> Chhatrapati
    Sambhajinagar, Osmanabad -> Dharashiv, Ahmednagar -> Ahilyanagar),
    keyed onto the dataset's LGD district codes.

    The ~44,600-row base dataset is rural "Village" entities only, which
    legitimately excludes a taluka's own headquarters whenever that's a
    town/city -- LGD tracks those as a separate "Urban Local Body" entity
    type (Municipal Corporation/Council/Nagar Panchayat), not a village.
    A farmer who lives in the headquarters town itself (confirmed reported:
    Jamner town in Jamner taluka, Jalgaon city in Jalgaon taluka -- both
    district HQ-named talukas, so this hits often) had nowhere to pick
    from. Fixed by merging in every Maharashtra row of that same repo's
    own `municipal-directory.csv` (Urban Local Body -> district/taluka
    LGD-code linkage) and `municipal/urban-local-body.csv` (the body's
    English/Marathi name) as additional village-table rows, deduplicated
    against the existing village list by (taluka, name) so a town that's
    *also* separately listed as a rural village (some are, e.g. a Nagar
    Panchayat upgrade that kept its old village record) isn't double-
    added. Added ~289 rows this way, closing the gap on 175 of 239 affected
    talukas outright -- the rest are cases where the taluka's own name is
    an administrative disambiguator with no matching place name at all
    (e.g. "Pune City", "Nagpur (Rural)"/"(Urban)", "Solapur North"/"South"),
    not a real missing entry, so there is nothing there to add.

    Taluka Marathi names are trickier: the LGD directory itself only
    carries English taluka names. Where a taluka's name matches a real
    village's name exactly (LGD village names are real government data,
    Marathi included), that village's spelling is borrowed -- true for
    about 60% of talukas. For the rest `name_mr` falls back to the English
    spelling rather than guessing a Devanagari transliteration that could
    be wrong on an official Annexure -- exactly the same "don't fabricate
    government data" policy already applied to the PMKSY subsidy rate. A
    fallback is visually obvious (Latin text where Marathi is expected)
    and is corrected the same way any wrong location name is: re-add it
    with the right spelling using the "+ Add" control next to that
    dropdown (see `POST /api/locations/talukas` below, which upgrades a
    placeholder in place instead of creating a duplicate).

    This only needs to run once per machine -- the guard below compares
    the DB's current village count against the CSV's own row count (a
    cheap line-count, not a full parse) and skips the full CSV-parsing +
    bulk-insert pass once they match, since re-checking ~45,000 rows one
    by one on every launch would be needlessly slow. Comparing against
    the file's actual count rather than a hardcoded guess means a
    database from an older install that only got a partial import (e.g.
    one built before this dataset reached its current size) still
    self-heals on its next start, instead of permanently believing it's
    already fully seeded. `POST /api/locations/*` (and the wizard's
    "+ Add" control) still work as the escape hatch for anything
    hyper-local this dataset doesn't have, e.g. a brand new revenue
    village."""
    if db.query(Village).count() >= _csv_row_count("mh_villages.csv"):
        return

    district_rows = _read_csv("mh_districts.csv")
    taluka_rows = _read_csv("mh_talukas.csv")
    village_rows = _read_csv("mh_villages.csv")

    lgd_to_district_id: dict[str, int] = {}
    for row in district_rows:
        district, _ = _get_or_create(
            db, District, name_en=row["name_en"], defaults={"name_mr": row["name_mr"], "lgd_code": row["lgd_code"]}
        )
        if not district.lgd_code:
            district.lgd_code = row["lgd_code"]
        lgd_to_district_id[row["lgd_code"]] = district.id
    db.flush()

    existing_taluka_keys = {(t.district_id, t.name_en) for t in db.query(Taluka.district_id, Taluka.name_en)}
    new_talukas = [
        {
            "district_id": lgd_to_district_id[row["district_lgd_code"]],
            "name_en": row["name_en"],
            "name_mr": row["name_mr"],
            "lgd_code": row["lgd_code"],
        }
        for row in taluka_rows
        if row["district_lgd_code"] in lgd_to_district_id
        and (lgd_to_district_id[row["district_lgd_code"]], row["name_en"]) not in existing_taluka_keys
    ]
    if new_talukas:
        db.bulk_insert_mappings(Taluka, new_talukas)
    db.flush()

    lgd_to_taluka_id = {t.lgd_code: t.id for t in db.query(Taluka.id, Taluka.lgd_code) if t.lgd_code}
    # Only talukas that already had villages before this bulk import (i.e.
    # none, in practice, once this has run) need a per-row duplicate check;
    # everything else can insert straight through without 44,600 SELECTs.
    talukas_with_existing_villages = {tid for (tid,) in db.query(Village.taluka_id).distinct()}
    existing_village_keys = set()
    if talukas_with_existing_villages:
        existing_village_keys = {
            (v.taluka_id, v.name_en)
            for v in db.query(Village.taluka_id, Village.name_en).filter(
                Village.taluka_id.in_(talukas_with_existing_villages)
            )
        }
    new_villages = [
        {
            "taluka_id": lgd_to_taluka_id[row["taluka_lgd_code"]],
            "name_en": row["name_en"],
            "name_mr": row["name_mr"],
            "lgd_code": row["lgd_code"],
        }
        for row in village_rows
        if row["taluka_lgd_code"] in lgd_to_taluka_id
        and (lgd_to_taluka_id[row["taluka_lgd_code"]], row["name_en"]) not in existing_village_keys
    ]
    if new_villages:
        db.bulk_insert_mappings(Village, new_villages)


def _seed_manufacturer_master(db: Session) -> None:
    """The shared cross-business manufacturer reference list (brief
    §5.3), sourced from `app/data/manufacturer_master.csv` -- the 174
    records supplied in "Pushkar_ERP_Clean_Manufacturer_Master.xlsx",
    transcribed verbatim (name/address/contact/mobile/email/PAN/PIN only
    -- the sheet's own notes are explicit that GSTIN, CML and district
    were deliberately left blank rather than invented, so this import
    carries no such columns at all; every row lands with
    review_status="Ready for review" and active_status="Pending
    verification" exactly as supplied, not assumed verified).

    Matched by name (the only field every source row actually has) so
    re-running this after a business has already authorised some of
    these doesn't create duplicates or disturb
    ManufacturingCompany.manufacturer_master_id references that already
    point at an existing row."""
    if db.query(ManufacturerMasterEntry).count() >= _csv_row_count("manufacturer_master.csv"):
        return
    existing_names = {m.name for m in db.query(ManufacturerMasterEntry.name)}
    rows = _read_csv("manufacturer_master.csv")
    new_entries = [
        {
            "source_sr_no": int(row["source_sr_no"]) if row["source_sr_no"] else None,
            "name": row["name"],
            "address": row["address"] or None,
            "contact_person": row["contact_person"] or None,
            "mobile": row["mobile"] or None,
            "email": row["email"] or None,
            "pan": row["pan"] or None,
            "pin_code_candidates": row["pin_code_candidates"] or None,
            "review_status": row["review_status"] or "Ready for review",
            "active_status": row["active_status"] or "Pending verification",
        }
        for row in rows
        if row["name"] not in existing_names
    ]
    if new_entries:
        db.bulk_insert_mappings(ManufacturerMasterEntry, new_entries)


def _seed_crops(db: Session) -> None:
    crops = [
        ("Cotton", "कापूस", 1.2, 0.6),
        ("Sugarcane", "ऊस", 1.5, 0.6),
        ("Banana", "केळी", 1.8, 1.5),
        ("Pomegranate", "डाळिंब", 4.5, 3.0),
        ("Onion", "कांदा", 0.45, 0.1),
        ("Soybean", "सोयाबीन", 0.45, 0.05),
    ]
    for name_en, name_mr, row, plant in crops:
        _get_or_create(
            db,
            Crop,
            name_en=name_en,
            defaults={"name_mr": name_mr, "default_row_spacing_m": row, "default_plant_spacing_m": plant},
        )


def _seed_required_documents(db: Session, business_id: int | None = None) -> None:
    """The documents a filing needs verified before a Delivery Challan can
    be created -- a starting default, not a fixed list: Settings ->
    Required Documents lets an owner add/remove types as the real process
    changes, per-scheme or applying to every scheme (scheme_id null).

    business_id=None is the legacy/startup path (see seed()'s own
    docstring on why) -- app/routers/businesses.py passes a real id so a
    newly registered business gets this same starting default instead of
    an empty list, without reaching into another business's rows."""
    # doc_type values match DocumentsPanel.tsx's own DOC_TYPES exactly --
    # a required type that can never actually be uploaded under a matching
    # name would silently never clear.
    docs = [
        ("application_receipt", "Application Receipt"),
        ("aadhaar", "Aadhaar Card"),
        ("farmer_id", "Farmer ID"),
        ("bank_passbook", "Bank Passbook"),
    ]
    for order, (doc_type, label) in enumerate(docs):
        _get_or_create(
            db,
            RequiredDocumentType,
            scheme_id=None,
            doc_type=doc_type,
            business_id=business_id,
            defaults={"label": label, "gates_delivery": True, "sort_order": order},
        )


def _seed_govt_links(db: Session) -> None:
    links = [
        ("Digital 7/12", "डिजिटल ७/१२", "https://digitalsatbara.mahabhumi.gov.in/dslr", 1),
        ("View 7/12 Online — FREE", "७/१२ ऑनलाईन पहा — मोफत", "https://bhulekh.mahabhumi.gov.in/", 2),
        ("Find Survey / CTS Number", "सर्वे / सिटीएस क्रमांक शोधा", "https://mahabhunakasha.mahabhumi.gov.in/", 3),
        ("View Land Records", "जमीन अभिलेख पहा", "https://bhulekh.mahabhumi.gov.in/", 4),
    ]
    for label_en, label_mr, url, order in links:
        _get_or_create(db, GovtRecordLink, url=url, label_en=label_en, defaults={"label_mr": label_mr, "sort_order": order})


def _seed_schemes(db: Session) -> None:
    pocra, _ = _get_or_create(
        db,
        Scheme,
        code="POCRA",
        defaults=dict(
            name_mr="नानाजी देशमुख कृषि संजीवनी प्रकल्प",
            name_en="Nanaji Deshmukh Krishi Sanjivani Prakalp",
            description_mr="सूक्ष्म सिंचन घटक · महाराष्ट्र शासन · जागतिक बँक सहाय्यित",
            description_en="Micro-irrigation component · Government of Maharashtra · World Bank assisted",
            authority_note="Drip and sprinkler. 90 / 80 / 75 % subsidy across the project's 21 districts.",
            reference_url="https://dbt.mahapocra.gov.in",
            is_built=True,
            is_active=True,
        ),
    )
    _get_or_create(
        db,
        SchemeSubsidyRate,
        scheme_id=pocra.id,
        revision_label="2024-06",
        defaults=dict(
            sc_st_pct=90.0,
            small_farmer_pct=80.0,
            other_pct=75.0,
            small_farmer_threshold_ha=2.0,
            is_active=True,
            effective_from="2024-06-01",
        ),
    )
    _get_or_create(
        db,
        SchemeSettings,
        scheme_id=pocra.id,
        defaults=dict(hsn_no="8424", financial_year=current_financial_year(), jurisdiction_town=None, cgst_pct=2.5, sgst_pct=2.5),
    )

    # Marathi name transcribed verbatim (anusvara-doubling from the source
    # PDF's font normalized, matching the convention already used for the
    # Annexure papers) from a real MahaDBT-generated Annexure 5 for this
    # scheme, not translated/guessed.
    pmksy, _ = _get_or_create(
        db,
        Scheme,
        code="PMKSY",
        defaults=dict(
            name_mr="प्रधानमंत्री कृषि सिंचाई योजना — प्रति थेंब अधिक पीक",
            name_en="Pradhan Mantri Krishi Sinchayee Yojana — Per Drop More Crop",
            description_mr="सूक्ष्म सिंचन · केंद्र पुरस्कृत",
            description_en="Micro-irrigation · Centrally sponsored",
            authority_note=(
                "Own paper layout (Parishishta-02, Parishishta-7, completion certificate, "
                "Parishishta-19 + tax invoice), transcribed from a real filled MahaDBT set "
                "the shop owner supplied (Dbt_File.pdf) -- these are genuinely different "
                "documents from PoCRA's own Annexure 5/6/7, not a reuse of them as an "
                "earlier build here had guessed. Subsidy rate (below) was read from the "
                "same owner-supplied circular (Pocra_File.pdf) forwarding the national "
                "PMKSY guidelines; it was AI-transcribed from a scanned table, not sourced "
                "from a live government page (network-blocked in this build environment), "
                "so it is worth a spot-check against the original circular before relying "
                "on it for a real farmer's subsidy."
            ),
            is_built=True,
            is_active=True,
        ),
    )
    # Backfill on a re-run too, so a database seeded before this scheme was
    # enabled picks up the corrected name and is_built flag without needing
    # to be deleted and recreated.
    pmksy.name_mr = "प्रधानमंत्री कृषि सिंचाई योजना — प्रति थेंब अधिक पीक"
    pmksy.is_built = True
    _get_or_create(
        db,
        SchemeSettings,
        scheme_id=pmksy.id,
        defaults=dict(hsn_no="8424", financial_year=current_financial_year(), jurisdiction_town=None, cgst_pct=2.5, sgst_pct=2.5),
    )
    _get_or_create(
        db,
        SchemeSubsidyRate,
        scheme_id=pmksy.id,
        revision_label="2025-10",
        defaults=dict(
            sc_st_pct=90.0,
            small_farmer_pct=80.0,
            other_pct=75.0,
            small_farmer_threshold_ha=2.0,
            is_active=True,
            effective_from="2025-10-24",
        ),
    )
    _get_or_create(
        db,
        Scheme,
        code="RKVY",
        defaults=dict(
            name_mr="राष्ट्रीय कृषि विकास योजना — पर ड्रॉप मोअर क्रॉप",
            name_en="Rashtriya Krishi Vikas Yojana — Per Drop More Crop",
            description_mr="सूक्ष्म सिंचन · केंद्र पुरस्कृत",
            description_en="Micro-irrigation · Centrally sponsored",
            authority_note="Per Drop More Crop has run under this name since 2022-23.",
            is_built=False,
            is_active=True,
        ),
    )


def _seed_catalog(db: Session, business_id: int | None = None) -> None:
    """business_id=None is the legacy/startup path, scoped to a real
    business only once app startup's backfill runs (see seed()'s own
    docstring). app/routers/businesses.py calls this again with a real
    id on registration, so a brand new business starts with the same
    generic product catalog instead of an empty one -- its own
    independent rows, never a reference to another business's."""
    # (category name, section, [(size_spec, unit, default_rate_rupees), ...])
    catalog: list[tuple[str, str, list[tuple[str, str, float]]]] = [
        ("Pipe", "fixed_cost", [
            ("90mm X 4 KG", "m", 0), ("75mm X 4 KG", "m", 130), ("63mm X 4 KG", "m", 90), ("50mm X 4 KG", "m", 0),
        ]),
        ("Lateral", "fixed_cost", [
            ("12mm X 4 X 40cm X 2 Class", "m", 12.5), ("12mm X 4 X 50cm X 2 Class", "m", 12.5),
            ("12mm X 4 X 60cm X 2 Class", "m", 12.5), ("12mm X 4 X 40cm X 3 Class", "m", 13.5),
            ("12mm X 4 X 50cm X 3 Class", "m", 13.5), ("12mm X 4 X 60cm X 3 Class", "m", 13.5),
            ("16mm X 4 X 40cm", "m", 0), ("16mm X 4 X 50cm", "m", 0), ("16mm X 4 X 60cm", "m", 0),
        ]),
        ("Filter", "fixed_cost", [
            ("Plastic 2.5 inch", "No.", 4053), ("Plastic 3 inch", "No.", 0),
            ("Metal 2.5 Inch", "No.", 0), ("Metal 3 inch", "No.", 0),
        ]),
        ("Sand Filter", "fixed_cost", [
            ("Metal Body 40 Meter Cube", "No.", 0), ("Metal Body 50 Meter Cube", "No.", 0),
            ("Plastic Body 40 Meter Cube", "No.", 0), ("Plastic Body 50 Meter Cube", "No.", 0),
        ]),
        ("Control Ball Valve", "fixed_cost", [
            ("90mm", "No.", 0), ("75mm", "No.", 0), ("63mm", "No.", 851), ("50mm", "No.", 0),
        ]),
        ("Flush Valve", "fixed_cost", [("63mm", "No.", 0), ("75mm", "No.", 0)]),
        ("HDPE Pipe", "fixed_cost", [("Custom", "m", 0)]),
        ("Riser Pipe", "fixed_cost", [("Custom", "No.", 0)]),
        ("Nozzle", "fixed_cost", [("Custom", "No.", 0)]),
        ("Sprinkler Assembly", "fixed_cost", [("Custom", "No.", 0)]),
        ("Grommet & Take Off", "pvc_fittings", [("12mm", "No.", 0), ("16mm", "No.", 0)]),
        ("End Cap", "pvc_fittings", [("12mm", "No.", 0), ("16mm", "No.", 0)]),
        ("Joiner", "pvc_fittings", [("12mm", "No.", 0), ("16mm", "No.", 0)]),
        ("Elbow", "pvc_fittings", [("63mm", "No.", 0), ("75mm", "No.", 0)]),
        ("Tee", "pvc_fittings", [("63mm", "No.", 0), ("75mm", "No.", 0)]),
        ("Reducer", "pvc_fittings", [("63mm X 75mm", "No.", 0), ("75mm X 90mm", "No.", 0)]),
        ("FTA", "pvc_fittings", [("75mm", "No.", 0)]),
        ("Solvent Cement", "pvc_fittings", [("500ml", "No.", 0)]),
    ]
    # Honest catalog -> BIS-category mapping for Annexure 5(A)/D/Stock Book
    # (app/services/bis_categories.py): only categories that correspond
    # cleanly to a fixed component are mapped; everything else stays
    # unmapped rather than guessed.
    component_category_by_name = {
        "Pipe": "pvc_pipe",
        "Lateral": "lateral",
        "Filter": "filter",
        "Sand Filter": "filter",
    }
    for order, (cat_name, section, sizes) in enumerate(catalog):
        category, _ = _get_or_create(
            db,
            ProductCategory,
            name=cat_name,
            section=section,
            business_id=business_id,
            defaults={"sort_order": order, "component_category": component_category_by_name.get(cat_name)},
        )
        # Backfill on a re-run too, so an existing database picks up the
        # mapping without needing to be deleted and recreated.
        category.component_category = component_category_by_name.get(cat_name)
        # Purchase-side GST suggestion (Product.gst_pct) -- 18% is the real
        # rate the shop is actually charged buying Pipe/PVC Fittings from a
        # supplier. This is never the sale-side rate charged to the farmer
        # (that stays flat on the Quotation regardless of product -- see
        # Product.gst_pct's own docstring in models/catalog.py); everything
        # else is left at 0 (no suggestion) since no other category's real
        # purchase rate has been confirmed.
        purchase_gst_pct = 18.0 if cat_name == "Pipe" or section == "pvc_fittings" else 0.0
        for s_order, (size_spec, unit, rate_rupees) in enumerate(sizes):
            product, _ = _get_or_create(
                db,
                Product,
                category_id=category.id,
                size_spec=size_spec,
                defaults={
                    "unit": unit,
                    "default_rate_paise": round(rate_rupees * 100),
                    "sort_order": s_order,
                    "gst_pct": purchase_gst_pct,
                    "business_id": business_id,
                },
            )
            # Backfill on a re-run too, so an existing database's Pipe/PVC
            # Fittings products pick up the 18% suggestion without needing
            # to be deleted and recreated.
            if purchase_gst_pct and not product.gst_pct:
                product.gst_pct = purchase_gst_pct


def seed_business_defaults(db: Session, business_id: int) -> None:
    """Called once, by POST /api/businesses, right after a new Business
    row is created -- its own copy of the generic reference data every
    business needs to actually function from day one (brief §2.1's "no
    real shop identity leaks into a new install," same reasoning as the
    very first business getting this at app startup, just scoped). Never
    reads or copies another business's own rows; every row this creates
    is independent and freshly generic."""
    _seed_catalog(db, business_id=business_id)
    _seed_required_documents(db, business_id=business_id)
    db.commit()


def run() -> None:
    from app.db import SessionLocal, engine, run_light_migrations
    from app.models import Base

    Base.metadata.create_all(engine)
    run_light_migrations()
    db = SessionLocal()
    try:
        seed(db)
        print("Seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
