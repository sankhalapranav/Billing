from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Business, Product, ProductCategory
from app.schemas import ProductCategoryOut, ProductOut
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("/categories", response_model=list[ProductCategoryOut])
def list_categories(db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return (
        db.query(ProductCategory)
        .filter(ProductCategory.business_id == business.id)
        .options(joinedload(ProductCategory.products))
        .order_by(ProductCategory.sort_order)
        .all()
    )


@router.get("", response_model=list[ProductOut])
def list_products(category: int | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    q = db.query(Product).filter(Product.is_active.is_(True), Product.business_id == business.id)
    if category:
        q = q.filter(Product.category_id == category)
    return q.order_by(Product.sort_order).all()


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    default_rate_paise: int,
    govt_rate_paise: int | None = None,
    gst_pct: float | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    product = db.get(Product, product_id)
    if not product or product.business_id != business.id:
        raise HTTPException(404, "Product not found")
    product.default_rate_paise = default_rate_paise
    if govt_rate_paise is not None:
        product.govt_rate_paise = govt_rate_paise
    if gst_pct is not None:
        product.gst_pct = gst_pct
    db.commit()
    db.refresh(product)
    return product
