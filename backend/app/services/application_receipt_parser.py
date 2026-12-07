"""Best-effort extraction of the application number and date from an
uploaded "Application Receipt" (अर्जाची पोहोच पावती) PDF -- specifically
MahaDBT/PMKSY's own format, not POCRA's (a different, unrelated receipt
format this parser was never checked against and shouldn't be trusted
for).

pypdf's text extraction garbles several Devanagari conjuncts in this
particular government-generated PDF's embedded font (confirmed against
a real sample receipt) -- "अर्ज क्रमांक" comes out as "अज\x00 क्रमांक",
for instance. The data VALUES this needs (the application number and
date) extract perfectly cleanly regardless, so both patterns below
anchor on plain digits/ASCII rather than the full correct Marathi label
spelling, which would be fragile against exactly this kind of
font-specific garbling. Never raises -- a failed/partial extraction
just means nothing gets auto-filled, falling back to manual entry same
as before this existed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from io import BytesIO

# "क्रमांक" (number) itself extracts intact even when the preceding
# "अर्ज" doesn't, so anchoring on it rather than the full "अर्ज क्रमांक"
# label survives that garbling. Falls back to the longest run of 10+
# digits anywhere in the document (an application number is 15 digits in
# every real sample seen; nothing else on this receipt -- survey/gat
# numbers, the time-of-day seconds -- is anywhere near that long) for a
# PDF where even "क्रमांक" itself comes out garbled some other way.
_APPLICATION_NUMBER_RE = re.compile(r"क्रमांक\s*:?\s*(\d{6,})")
_LONG_DIGIT_RUN_RE = re.compile(r"\b(\d{10,})\b")

# The one unambiguous ISO-date-shaped string on the whole receipt --
# survives regardless of any label garbling since it's never Devanagari
# to begin with.
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


@dataclass
class ParsedApplicationReceipt:
    application_number: str | None
    application_date: str | None

    @property
    def found_anything(self) -> bool:
        return bool(self.application_number or self.application_date)


def parse_mahadbt_application_receipt(text: str) -> ParsedApplicationReceipt:
    number_match = _APPLICATION_NUMBER_RE.search(text) or _LONG_DIGIT_RUN_RE.search(text)
    date_match = _DATE_RE.search(text)
    return ParsedApplicationReceipt(
        application_number=number_match.group(1) if number_match else None,
        application_date=date_match.group(1) if date_match else None,
    )


def extract_pdf_text(file_bytes: bytes) -> str:
    """Empty string on anything that isn't a readable PDF -- a farmer
    document upload should never fail just because this best-effort
    extraction couldn't make sense of the file."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(file_bytes))
        return "".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        return ""
