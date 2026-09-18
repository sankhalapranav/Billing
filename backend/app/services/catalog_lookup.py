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


def find_product(db: Session, category_name: str, size_spec: str) -> Product | None:
    return (
        db.query(Product)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .filter(ProductCategory.name == category_name, Product.size_spec == size_spec, Product.is_active.is_(True))
        .first()
    )
