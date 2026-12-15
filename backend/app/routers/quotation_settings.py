from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, QuotationSettings
from app.schemas import QuotationSettingsIn, QuotationSettingsOut
from app.services.permissions import require_permission
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/quotation-settings", tags=["quotation-settings"])


def _get_or_init(db: Session, business: Business) -> QuotationSettings:
    settings = db.query(QuotationSettings).filter(QuotationSettings.business_id == business.id).first()
    if not settings:
        settings = QuotationSettings(business_id=business.id)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("", response_model=QuotationSettingsOut)
def get_quotation_settings(db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_or_init(db, business)


@router.put("", response_model=QuotationSettingsOut)
def update_quotation_settings(
    payload: QuotationSettingsIn, db: Session = Depends(get_db), business: Business = Depends(require_permission("manage_settings"))
):
    settings = _get_or_init(db, business)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(settings, k, v)
    db.commit()
    db.refresh(settings)
    return settings
