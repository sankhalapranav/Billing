"""Derives the ordered, de-duplicated list of "batch number" labels a
Quotation or Invoice should show -- one per distinct main-item
description, matching how a real pre-printed Quotation form only ever
asks for a batch number per core drip component (Inline, Pipe 63mm,
Pipe 75mm, Filter, ...), never per fitting/accessory (grommets, elbows,
tees, ...). "Main" here is exactly QuotationItem/InvoiceItem.section ==
"fixed_cost", the same split BoqItem already uses for its own two
printed subtotal sections.

Quotation and Invoice derive the *values* for these labels differently
(see quotation_batch_numbers/invoice_batch_numbers below), but share this
one label-derivation rule so the two documents are never out of step with
each other on what counts as a "batch item" in the first place.
"""
from __future__ import annotations

from typing import Protocol


class _HasSectionAndDescription(Protocol):
    description: str
    section: str


def batch_category_labels(items: list[_HasSectionAndDescription]) -> list[str]:
    labels: list[str] = []
    seen: set[str] = set()
    for item in items:
        if item.section != "fixed_cost":
            continue
        label = (item.description or "").strip()
        if not label or label in seen:
            continue
        seen.add(label)
        labels.append(label)
    return labels


def quotation_batch_numbers(quotation) -> dict[str, str]:
    """Label -> batch number, typed in by hand (there's no real stock
    allocation yet at Quotation stage) -- blank for a label with nothing
    saved for it yet, same as a blank line on a paper form."""
    stored = quotation.batch_numbers or {}
    return {label: stored.get(label, "") for label in batch_category_labels(quotation.items)}


def invoice_batch_numbers(invoice) -> dict[str, str]:
    """Label -> batch number(s), read straight from each item's own real
    batch_no (set per line at Tax Invoice time -- see InvoiceItem.batch_no)
    rather than typed in separately. More than one distinct batch_no
    under the same description (two deliveries of the same item from
    different purchase batches) joins with "/" rather than picking one
    arbitrarily -- the whole reason this is "more than one batch number"
    and not just one field."""
    by_label: dict[str, list[str]] = {}
    for item in invoice.items:
        if item.section != "fixed_cost":
            continue
        label = (item.description or "").strip()
        if not label:
            continue
        batch = (item.batch_no or "").strip()
        bucket = by_label.setdefault(label, [])
        if batch and batch not in bucket:
            bucket.append(batch)
    return {label: "/".join(values) for label, values in by_label.items()}
