from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import SchemeFile
from app.services import papers

router = APIRouter(prefix="/api/scheme-files/{file_id}/papers", tags=["papers"])

VALID_TYPES = {"annexure-5", "annexure-6", "annexure-7", "tax-invoice"}


def _get_scheme_file(file_id: int, db: Session) -> SchemeFile:
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    return sf


@router.get("/all", response_class=HTMLResponse)
def all_papers(file_id: int, tax_invoice_lang: str = "mr", db: Session = Depends(get_db)):
    sf = _get_scheme_file(file_id, db)
    return papers.render_all_papers(sf, db, tax_invoice_lang)


@router.get("/{paper_type}", response_class=HTMLResponse)
def one_paper(file_id: int, paper_type: str, lang: str = "mr", db: Session = Depends(get_db)):
    if paper_type not in VALID_TYPES:
        raise HTTPException(404, f"Unknown paper type '{paper_type}'")
    # Only the Tax Invoice (the shop's own commercial document) supports
    # a language choice -- Annexure 5/6/7 are fixed government legal
    # text, unaffected by `lang`, same as render_single/render_all_papers
    # themselves already enforce.
    sf = _get_scheme_file(file_id, db)
    return papers.render_single(paper_type, sf, db, lang)
