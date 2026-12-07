import shutil

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db import UPLOAD_DIR, get_db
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
    """Serves the raw logo file -- used for the Settings page's own
    preview. Print templates never fetch this over HTTP; they embed the
    same file as a base64 data URI (logo_data_uri) so a printed/PDF'd
    document is self-contained."""
    settings = _get_or_init(db)
    if not settings.logo_path:
        raise HTTPException(404, "No logo uploaded")
    path = UPLOAD_DIR / settings.logo_path
    if not path.is_file():
        raise HTTPException(404, "No logo uploaded")
    return FileResponse(path)


@router.post("/logo", response_model=SettingsOut)
def upload_logo(file: UploadFile, db: Session = Depends(get_db)):
    """The shop's own logo, printed on Quotation/Tax Invoice/Delivery
    Challan headers (app/services/print_templates.py::logo_data_uri).
    Replaces any previous logo -- a shop only ever has one."""
    suffix = "." + file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else ""
    if suffix not in _LOGO_ALLOWED_SUFFIXES:
        raise HTTPException(400, "Logo must be a PNG, JPG or SVG image.")

    settings = _get_or_init(db)
    if settings.logo_path:
        old = UPLOAD_DIR / settings.logo_path
        old.unlink(missing_ok=True)

    dest_name = f"shop_logo{suffix}"
    dest = UPLOAD_DIR / dest_name
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    settings.logo_path = dest_name
    db.commit()
    db.refresh(settings)
    return settings


@router.delete("/logo", response_model=SettingsOut)
def remove_logo(db: Session = Depends(get_db)):
    settings = _get_or_init(db)
    if settings.logo_path:
        (UPLOAD_DIR / settings.logo_path).unlink(missing_ok=True)
        settings.logo_path = None
        db.commit()
        db.refresh(settings)
    return settings
