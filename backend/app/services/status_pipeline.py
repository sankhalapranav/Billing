"""Per-scheme status-pipeline sequences -- POCRA and MahaDBT (PMKSY) don't
follow the same real government process (MahaDBT's lottery/selection
step and its own document-verification stage have no POCRA equivalent),
so one shared sequence doesn't honestly fit both. Dispatched by scheme
code, the same pattern as app/services/papers.py::PAPERS_BY_SCHEME_CODE.
A scheme with no entry here falls back to the POCRA sequence (the
simpler, more common shape) rather than erroring -- RKVY, or any future
scheme, until it has its own confirmed real sequence to transcribe.

This is code-level configuration, not yet a database table an owner can
edit from Settings -- the same tradeoff already made for the papers
dispatch table.
"""
from __future__ import annotations

POCRA_STAGES = [
    "being_prepared",
    "presanction_received",
    "tax_invoice_issued",
    "set_installed",
    "subsidy_claimed",
    "subsidy_received",
]

MAHADBT_STAGES = [
    "being_prepared",
    "selection_pending",
    "presanction_received",
    "documents_verified",
    "tax_invoice_issued",
    "set_installed",
    "subsidy_claimed",
    "subsidy_received",
]

STAGE_SEQUENCE_BY_SCHEME_CODE: dict[str, list[str]] = {
    "POCRA": POCRA_STAGES,
    "PMKSY": MAHADBT_STAGES,
}

STAGE_LABELS: dict[str, str] = {
    "being_prepared": "Being Prepared",
    "selection_pending": "Selection / Lottery",
    "presanction_received": "Pre-sanction Received",
    "documents_verified": "Documents Verified",
    "tax_invoice_issued": "Tax Invoice Issued",
    "set_installed": "Set Installed",
    "subsidy_claimed": "Subsidy Claimed",
    "subsidy_received": "Subsidy Received",
}

# Which SchemeFile column remembers the date a stage was reached -- also
# doubles as the set of stages advance_status() will accept manually (see
# routers/scheme_files.py). "being_prepared" is the starting state, never
# advanced *into*, so it has none.
STAGE_DATE_FIELD: dict[str, str] = {
    "selection_pending": "selection_date",
    "presanction_received": "presanction_date",  # set by the dedicated /presanction endpoint, not /advance
    "documents_verified": "documents_verified_date",
    "tax_invoice_issued": "tax_invoice_issued_date",
    "set_installed": "set_installed_date",
    "subsidy_claimed": "subsidy_claimed_date",
    "subsidy_received": "subsidy_received_date",
}


def stages_for_scheme_code(scheme_code: str | None) -> list[str]:
    return STAGE_SEQUENCE_BY_SCHEME_CODE.get(scheme_code or "", POCRA_STAGES)
