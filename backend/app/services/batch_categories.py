"""Derives the ordered, de-duplicated list of "batch number" labels the
Tax Invoice should show -- one per distinct main-item description,
matching how a real pre-printed dealer form only ever asks for a batch
number per core drip component (Inline, Pipe 63mm, Pipe 75mm, Filter,
...), never per fitting/accessory (grommets, elbows, tees, ...). "Main"
here is exactly InvoiceItem.section == "fixed_cost", the same split
BoqItem already uses for its own two printed subtotal sections.

Quotation never shows a batch-number block at all -- no real stock is
allocated yet when one is drafted, so there's nothing honest to show;
batch_no only exists once a line is actually on a Tax Invoice or
Delivery Challan.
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


def invoice_batch_numbers(invoice) -> dict[str, str]:
    """Label -> batch number(s), read straight from each item's own real
    batch_no (set per line at Tax Invoice time -- see InvoiceItem.batch_no)
    rather than typed in separately. More than one distinct batch_no
    under the same description (two deliveries of the same item from
    different purchase batches) joins with "/" rather than picking one
    arbitrarily -- the whole reason this is "more than one batch number"
    and not just one field."""
    by_label: dict[str, list[str]] = {label: [] for label in batch_category_labels(invoice.items)}
    for item in invoice.items:
        label = (item.description or "").strip()
        if label not in by_label:
            continue
        batch = (item.batch_no or "").strip()
        if batch and batch not in by_label[label]:
            by_label[label].append(batch)
    return {label: "/".join(values) for label, values in by_label.items()}
