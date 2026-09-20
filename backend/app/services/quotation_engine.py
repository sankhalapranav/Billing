"""Quotation / invoice totals.

Formula validated against the reference recording's own printed example
(REFERENCE_ANALYSIS.md "Validated formulas"):

    line_amount   = qty * rate
    subtotal      = sum(line_amount)
    cgst          = subtotal * cgst_pct / 100
    sgst          = subtotal * sgst_pct / 100
    grand_total   = subtotal + cgst + sgst
    subsidy       = grand_total * subsidy_pct / 100   (on the TAX-INCLUSIVE total)
    farmer_payable = grand_total - subsidy + file_expense

file_expense is a one-time paperwork/filing charge some shops pass on to
the farmer -- it sits outside subtotal/cgst/sgst (never taxed) and is
added straight onto what the farmer owes, same placement the reference
recording's own quotation screen gives it (a line item of its own,
alongside Subsidy and Amount Farmer Needs to Pay, not part of the taxed
material total).

All money handled in integer paise; percentages are plain floats (e.g. 2.5).
"""
from __future__ import annotations

from dataclasses import dataclass


def paise(rupees: float) -> int:
    return round(rupees * 100)


def rupees(p: int) -> float:
    return round(p / 100, 2)


@dataclass
class LineItem:
    quantity: float
    rate_paise: int

    @property
    def amount_paise(self) -> int:
        return round(self.quantity * self.rate_paise)


@dataclass
class QuotationTotals:
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    grand_total_paise: int
    subsidy_paise: int
    farmer_payable_paise: int


def compute_totals(
    items: list[LineItem],
    cgst_pct: float,
    sgst_pct: float,
    subsidy_pct: float,
    file_expense_paise: int = 0,
) -> QuotationTotals:
    subtotal = sum(item.amount_paise for item in items)
    cgst = round(subtotal * cgst_pct / 100)
    sgst = round(subtotal * sgst_pct / 100)
    grand_total = subtotal + cgst + sgst
    subsidy = round(grand_total * subsidy_pct / 100)
    farmer_payable = grand_total - subsidy + file_expense_paise
    return QuotationTotals(
        subtotal_paise=subtotal,
        cgst_paise=cgst,
        sgst_paise=sgst,
        grand_total_paise=grand_total,
        subsidy_paise=subsidy,
        farmer_payable_paise=farmer_payable,
    )


def subsidy_pct_for(area_ha: float, category: str, rate) -> float:
    """rate: a SchemeSubsidyRate row (or any object with the 3 pct fields)."""
    if category and category.upper() in {"SC", "ST", "SC/ST"}:
        return rate.sc_st_pct
    if area_ha is not None and area_ha <= rate.small_farmer_threshold_ha:
        return rate.small_farmer_pct
    return rate.other_pct
