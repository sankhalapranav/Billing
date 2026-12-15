from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, SchemeFile
from app.services import papers
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/scheme-files/{file_id}/papers", tags=["papers"])


def _get_scheme_file(file_id: int, db: Session, business: Business) -> SchemeFile:
    sf = db.get(SchemeFile, file_id)
    if not sf or sf.business_id != business.id:
        raise HTTPException(404, "Scheme file not found")
    return sf


@router.get("/available")
def available_papers(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Which paper types actually apply to this scheme file's own scheme
    (POCRA's Annexure 5/6/7 vs. PMKSY's own, different Parishishta set)
    -- so a caller doesn't have to hardcode one fixed list across every
    scheme (see PapersPanel.tsx / PrintDocuments.tsx)."""
    sf = _get_scheme_file(file_id, db, business)
    return papers.available_papers(sf, db)


@router.get("/all", response_class=HTMLResponse)
def all_papers(
    file_id: int, tax_invoice_lang: str = "mr", db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    sf = _get_scheme_file(file_id, db, business)
    return papers.render_all_papers(sf, db, tax_invoice_lang)


@router.get("/{paper_type}", response_class=HTMLResponse)
def one_paper(
    file_id: int,
    paper_type: str,
    lang: str = "mr",
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    # Only the Tax Invoice (the shop's own commercial document) supports
    # a language choice -- every government paper is fixed legal text,
    # unaffected by `lang`, same as render_single/render_all_papers
    # themselves already enforce.
    sf = _get_scheme_file(file_id, db, business)
    html = papers.render_single(paper_type, sf, db, lang)
    if html is None:
        raise HTTPException(404, f"'{paper_type}' is not a paper for this scheme file's scheme")
    return html
