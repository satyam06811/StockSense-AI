"""Raw and cleaned transaction ORM models separating original vs processed data."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.upload_history import UploadHistory


class RawTransaction(Base):
    """Immutable original row snapshot from an uploaded retail dataset."""

    __tablename__ = "raw_transactions"
    __table_args__ = (
        Index("ix_raw_transactions_upload_row", "upload_id", "row_number"),
        Index("ix_raw_transactions_business_upload", "business_id", "upload_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    upload_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("upload_history.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    upload: Mapped["UploadHistory"] = relationship(
        "UploadHistory", back_populates="raw_transactions"
    )


class CleanedTransaction(Base):
    """Processed, audited retail row categorized without silent record deletion."""

    __tablename__ = "cleaned_transactions"
    __table_args__ = (
        Index("ix_cleaned_tx_upload_status", "upload_id", "record_status"),
        Index("ix_cleaned_tx_business_upload", "business_id", "upload_id"),
        Index("ix_cleaned_tx_business_invoice", "business_id", "invoice_no"),
        Index("ix_cleaned_tx_biz_status_date", "business_id", "record_status", "invoice_date"),
        Index("ix_cleaned_tx_biz_stock", "business_id", "stock_code"),
        Index("ix_cleaned_tx_biz_country", "business_id", "country"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    upload_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("upload_history.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    raw_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Standardized fields mapped from uploaded file
    invoice_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    stock_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    invoice_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    unit_price: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    line_total: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2), nullable=True
    )
    customer_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    # Audit & Classification Flags (never silently discard)
    record_status: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # ordinary_sale | cancellation | duplicate_flagged | quarantined
    is_cancellation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_missing_customer_id: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    issue_flags: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    cleaning_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    upload: Mapped["UploadHistory"] = relationship(
        "UploadHistory", back_populates="cleaned_transactions"
    )
