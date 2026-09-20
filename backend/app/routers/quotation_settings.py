from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import QuotationSettings
from app.schemas import QuotationSettingsIn, QuotationSettingsOut

router = APIRouter(prefix="/api/quotation-settings", tags=["quotation-settings"])


def _get_or_init(db: Session) -> QuotationSettings:
    settings = db.query(QuotationSettings).first()
    if not settings:
        settings = QuotationSettings()
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("", response_model=QuotationSettingsOut)
def get_quotation_settings(db: Session = Depends(get_db)):
    return _get_or_init(db)


@router.put("", response_model=QuotationSettingsOut)
def update_quotation_settings(payload: QuotationSettingsIn, db: Session = Depends(get_db)):
    settings = _get_or_init(db)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(settings, k, v)
    db.commit()
    db.refresh(settings)
    return settings
