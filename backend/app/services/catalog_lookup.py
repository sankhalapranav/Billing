"""Shared exact-match catalog product lookup -- used wherever an
area-based material reference table needs to attach a real product/rate
to a generated line (BOQ's from-area-lookup, the Quick Quotation flow).

Only ever an exact category+size_spec match against the real catalog --
e.g. the area-lookup table's own "63mm X 4 KG" pipe row against a seeded
Pipe product of that same size_spec. Never a fuzzy or partial match: a
wrong auto-link (the wrong pipe class, say) is worse than leaving the row
unlinked for the operator to pick themselves, same rule this app applies
to every other auto-fill.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Product, ProductCategory


def find_product(db: Session, business_id: int, category_name: str, size_spec: str) -> Product | None:
    return (
        db.query(Product)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .filter(
            Product.business_id == business_id,
            ProductCategory.name == category_name,
            Product.size_spec == size_spec,
            Product.is_active.is_(True),
        )
        .first()
    )


def find_lateral_product(db: Session, business_id: int, lateral_size: str) -> Product | None:
    """Unlike find_product's exact size_spec match, the Lateral category
    has several dripper-class/spacing variants per diameter (e.g.
    "12mm X 4 X 40cm X 2 Class" vs "...3 Class") -- there's no single
    honest "the" 12mm product. Once the farmer's lateral diameter is
    fixed on the scheme file, this picks the catalog's own first
    (lowest sort_order) product of that diameter as a sensible default
    -- still a real, editable BOQ product_id, not a guess the operator
    can't see or change."""
    return (
        db.query(Product)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .filter(
            Product.business_id == business_id,
            ProductCategory.name == "Lateral",
            Product.size_spec.like(f"{lateral_size}%"),
            Product.is_active.is_(True),
        )
        .order_by(Product.sort_order)
        .first()
    )
