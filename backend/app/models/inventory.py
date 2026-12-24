"""Inventory ORM model for retail stock levels, supplier info, and replenishment rules."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.product import Product


class Inventory(Base):
    """Stock balance, supplier metadata, and threshold settings per business SKU."""

    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "product_id", name="uq_inventory_business_product"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    opening_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    minimum_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lead_time_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    safety_stock_override: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    reorder_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    unit_cost: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    supplier_name: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    supplier_contact: Mapped[Optional[str]] = mapped_column(
        String(180), nullable=True
    )
    data_source: Mapped[str] = mapped_column(
        String(40), nullable=False, default="manual"
    )
    stock_as_of_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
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
        "Business", back_populates="inventory_records"
    )
    product: Mapped["Product"] = relationship("Product", back_populates="inventory")
