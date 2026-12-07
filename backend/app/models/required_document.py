from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimestampedBase


class RequiredDocumentType(TimestampedBase):
    """What documents a filing needs on file before certain actions (e.g.
    Delivery Challan creation) are allowed -- configurable rather than
    hardcoded, since which papers are required is a real-world policy
    that changes. scheme_id null means "applies to every scheme"; a row
    scoped to one scheme layers on top of the global ones."""

    __tablename__ = "required_document_types"

    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id"), nullable=True)
    doc_type: Mapped[str] = mapped_column(String)
    label: Mapped[str] = mapped_column(String)
    # Whether an unverified/missing document of this type blocks Delivery
    # Challan creation -- a document type can exist for record-keeping
    # without being a hard gate.
    gates_delivery: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
