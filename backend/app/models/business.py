"""Business ORM model."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.inventory import Inventory
    from app.models.product import Product
    from app.models.sale import Sale
    from app.models.upload_history import UploadHistory
    from app.models.user import User


class Business(Base):
    """Retail business tenant owned by a user."""

    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_name: Mapped[str] = mapped_column(String(180), nullable=False)
    business_type: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True, default="Retail"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    owner: Mapped["User"] = relationship("User", back_populates="businesses")
    products: Mapped[List["Product"]] = relationship(
        "Product", back_populates="business", cascade="all, delete-orphan"
    )
    customers: Mapped[List["Customer"]] = relationship(
        "Customer", back_populates="business", cascade="all, delete-orphan"
    )
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="business", cascade="all, delete-orphan"
    )
    inventory_records: Mapped[List["Inventory"]] = relationship(
        "Inventory", back_populates="business", cascade="all, delete-orphan"
    )
    upload_history: Mapped[List["UploadHistory"]] = relationship(
        "UploadHistory", back_populates="business", cascade="all, delete-orphan"
    )
