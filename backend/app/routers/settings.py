from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Settings
from app.schemas import SettingsIn, SettingsOut

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _get_or_init(db: Session) -> Settings:
    settings = db.query(Settings).first()
    if not settings:
        settings = Settings()
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db)):
    return _get_or_init(db)


@router.put("", response_model=SettingsOut)
def update_settings(payload: SettingsIn, db: Session = Depends(get_db)):
    settings = _get_or_init(db)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(settings, k, v)
    db.commit()
    db.refresh(settings)
    return settings


@router.put("/ui-language", response_model=SettingsOut)
def set_ui_language(language: str, db: Session = Depends(get_db)):
    settings = _get_or_init(db)
    settings.ui_language = language
    db.commit()
    db.refresh(settings)
    return settings


_LOGO_ALLOWED_SUFFIXES = {".png", ".jpg", ".jpeg", ".svg"}


@router.get("/logo")
def get_logo(db: Session = Depends(get_db)):
    """Serves the raw logo bytes -- used for the Settings page's own
    preview. Print templates never fetch this over HTTP; they embed the
    same bytes as a base64 data URI (logo_data_uri) so a printed/PDF'd
    document is self-contained. Stored in the database (logo_data), not
    on disk -- see Settings.logo_data's own comment for why."""
    settings = _get_or_init(db)
    if not settings.logo_data:
        raise HTTPException(404, "No logo uploaded")
    return Response(content=settings.logo_data, media_type=settings.logo_content_type or "application/octet-stream")


@router.post("/logo", response_model=SettingsOut)
def upload_logo(file: UploadFile, db: Session = Depends(get_db)):
    """The shop's own logo, printed on Quotation/Tax Invoice/Delivery
    Challan headers (app/services/print_templates.py::logo_data_uri).
    Replaces any previous logo -- a shop only ever has one."""
    suffix = "." + file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else ""
    if suffix not in _LOGO_ALLOWED_SUFFIXES:
        raise HTTPException(400, "Logo must be a PNG, JPG or SVG image.")

    settings = _get_or_init(db)
    settings.logo_path = f"shop_logo{suffix}"
    settings.logo_data = file.file.read()
    settings.logo_content_type = file.content_type
    db.commit()
    db.refresh(settings)
    return settings


@router.delete("/logo", response_model=SettingsOut)
def remove_logo(db: Session = Depends(get_db)):
    settings = _get_or_init(db)
    settings.logo_path = None
    settings.logo_data = None
    settings.logo_content_type = None
    db.commit()
    db.refresh(settings)
    return settings
