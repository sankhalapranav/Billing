from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Product, ProductCategory
from app.schemas import ProductCategoryOut, ProductOut

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("/categories", response_model=list[ProductCategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return (
        db.query(ProductCategory)
        .options(joinedload(ProductCategory.products))
        .order_by(ProductCategory.sort_order)
        .all()
    )


@router.get("", response_model=list[ProductOut])
def list_products(category: int | None = None, db: Session = Depends(get_db)):
    q = db.query(Product).filter(Product.is_active.is_(True))
    if category:
        q = q.filter(Product.category_id == category)
    return q.order_by(Product.sort_order).all()


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, default_rate_paise: int, govt_rate_paise: int | None = None, db: Session = Depends(get_db)
):
    product = db.get(Product, product_id)
    product.default_rate_paise = default_rate_paise
    if govt_rate_paise is not None:
        product.govt_rate_paise = govt_rate_paise
    db.commit()
    db.refresh(product)
    return product
