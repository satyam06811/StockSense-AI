"""UploadHistory ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.upload_data import CleanedTransaction, RawTransaction


class UploadHistory(Base):
    """Audit trail and processing metadata for uploaded retail datasets."""

    __tablename__ = "upload_history"
    __table_args__ = (
        Index("ix_upload_history_business_status", "business_id", "upload_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    upload_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="pending", index=True
    )
    file_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    original_file_path: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True
    )
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ordinary_sales_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cancellation_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quarantined_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_customer_rows: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    detected_columns_json: Mapped[Optional[List[str]]] = mapped_column(
        JSON, nullable=True
    )
    column_mapping_json: Mapped[Optional[Dict[str, Optional[str]]]] = mapped_column(
        JSON, nullable=True
    )
    quality_report_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    cleaning_decisions_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    cleaning_log_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON, nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    business: Mapped["Business"] = relationship(
        "Business", back_populates="upload_history"
    )
    raw_transactions: Mapped[List["RawTransaction"]] = relationship(
        "RawTransaction", back_populates="upload", cascade="all, delete-orphan"
    )
    cleaned_transactions: Mapped[List["CleanedTransaction"]] = relationship(
        "CleanedTransaction", back_populates="upload", cascade="all, delete-orphan"
    )
