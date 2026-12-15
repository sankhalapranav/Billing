# MahaDBT / PoCRA Workflow

How a government drip-irrigation subsidy scheme filing is tracked, from
`app/models/scheme_files.py`, `app/services/status_pipeline.py`,
`app/services/papers.py` and `app/services/quotation_engine.py`. There
is no live MahaDBT/PoCRA portal API integration anywhere in this app —
everything below is an assisted, manual-entry workflow: the shop
records what the government portal/office told them, this app tracks
it, generates the paperwork, and computes the numbers; nothing is
submitted automatically and nothing here claims otherwise.

## 1. The two supported schemes, and why they're not one sequence

`PoCRA` (Nanaji Deshmukh Krushi Sanjivani Prakalp) and `PMKSY` (which
this app's own UI labels "MahaDBT") are configured as two distinct
`Scheme` rows with their own stage sequences
(`status_pipeline.py::STAGE_SEQUENCE_BY_SCHEME_CODE`) — they are
genuinely different real government processes, not the same form with
a different name:

| POCRA stages | MahaDBT (PMKSY) stages |
|---|---|
| Being Prepared | Being Prepared |
| — | Selection / Lottery |
| Pre-sanction Received | Pre-sanction Received |
| — | Documents Verified |
| Tax Invoice Issued | Tax Invoice Issued |
| Set Installed | Set Installed |
| Subsidy Claimed | Subsidy Claimed |
| Subsidy Received | Subsidy Received |

MahaDBT has a lottery/selection step and its own document-verification
stage with no POCRA equivalent; POCRA has neither. A scheme with no
entry in this table (any future scheme added without its own confirmed
sequence) falls back to the simpler POCRA sequence rather than erroring.

Each stage after "Being Prepared" is paired with the `SchemeFile` column
that remembers when it was reached (`STAGE_DATE_FIELD`) — these are the
same 7 independent status dimensions a filing tracks (quotation,
filing, documents, delivery, invoice, payment, subsidy — see
`app/services/filing_summary.py`), not one single collapsed "status".

## 2. Moving a filing through its pipeline

- **Pre-sanction** has its own dedicated endpoint
  (`POST /scheme-files/{id}/presanction`, a number + date + the actual
  letter upload), not the generic advance button — it's richer than a
  date. A **30-day validity countdown** is computed fresh on every read
  from that date (`PRESANCTION_VALIDITY_DAYS = 30`, `app/schemas.py`),
  never stored, so it's always correct even if nobody opens the filing
  for weeks.
- Every other stage advances via `POST /scheme-files/{id}/advance/
  {target_status}` — a manual button click per stage, never automatic.
  Only the exact next stage in that scheme's own sequence is accepted;
  a filing can't skip a step or be clicked twice into the same stage.
- `tax_invoice_issued_date` is the one exception: it's set automatically
  the moment a real Tax Invoice is actually created
  (`quotations.py::convert_to_invoice`), with the manual advance
  endpoint kept as a fallback for a filing whose invoice predates that
  automatic wiring.
- `subsidy_claimed`/`subsidy_received` each carry a real rupee amount
  (`subsidy_claimed_amount_paise`/`subsidy_received_amount_paise`) —
  what was actually filed for / actually received, **never** the
  quotation's own up-front `subsidy_paise` estimate, so a shop can see
  whether what was quoted, claimed and received for this file line up.
  See `GET /api/reports/subsidy-receivable` for the aggregate view
  across every filing, kept structurally separate from what farmers
  themselves owe the shop.

## 3. District-based filing restriction

Before any of the above: if the business has authorised scheme-filing
districts (see `MANUFACTURER_AND_GST_CONFIGURATION.md` §3), creating,
editing or advancing a filing is blocked outright for land outside
them. This check runs independently of everything else in this
document.

## 4. Eligibility and the document checklist

`app/services/document_checklist.py::document_checklist()` returns the
scheme's configured document types (`RequiredDocumentType`, itself
tenant- and optionally scheme-scoped) against what's actually been
uploaded for this farmer, each with its own per-document
`verification_status`/`verification_date`/`rejection_reason`
(`FarmerDocument`) — a document isn't just "present", it can be marked
verified or rejected with a reason. `pending_gating_documents()` is
what actually blocks a Delivery Challan: a document type flagged
`gates_delivery=True` must be `verified`, not merely uploaded, before
stock can move against this filing.

## 5. Subsidy rate — genuinely area-tiered, not flat

`app/services/quotation_engine.py::subsidy_pct_for()`:

```
SC/ST category           -> rate.sc_st_pct          (seeded 90%)
area_ha <= threshold (2ha) -> rate.small_farmer_pct  (seeded 80%)
area_ha > threshold        -> rate.other_pct         (seeded 75%)
```

`SchemeSubsidyRate` is versioned (`effective_from`, `is_active`) per
scheme, so a rate change doesn't rewrite history — a filing created
under the old rate keeps the rate it was created under
(`SchemeFile.subsidy_rate_id`). GST is independently configurable at
line-item, document-header, and scheme-default level
(`cgst_pct`/`sgst_pct` on `QuotationItem`/`InvoiceItem`,
`Quotation`/`Invoice`, and `Scheme` respectively) — never one flat rate
applied to every product.

## 6. Paperwork — Annexures and scheme-specific forms

`app/services/papers.py::PAPERS_BY_SCHEME_CODE` dispatches by scheme
code, the same pattern as the stage sequences above:

- **POCRA**: Annexure 6 (design layout), Annexure 5 (completion
  certificate), Annexure 7 (undertaking).
- **PMKSY/MahaDBT**: its own layout certificate, Annexure-02 (moka/site
  inspection), Annexure-7 (undertaking — a different form from POCRA's
  own Annexure 7, despite the shared number), completion certificate,
  and Annexure-19 (joint-holder consent).

Each is rendered as printable HTML from the filing's own recorded data
— nothing here is submitted anywhere; printing and hand-delivering (or
uploading to the portal yourself) is the actual government process this
assists, not replaces.

## 7. What this app does not do

No live MahaDBT or PoCRA portal API call exists anywhere — no
auto-submission, no auto-status-pull, no automatic eligibility check
against a government system. Every date, number, and status above is
either entered by the shop from what the portal/office actually told
them, or computed from numbers already in this database (the
pre-sanction countdown, the subsidy split). If official MahaDBT/PoCRA
APIs ever become available and authorised, that would be new,
separately-scoped work — not something to assume is already partially
wired up here.
