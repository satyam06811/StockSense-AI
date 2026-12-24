"""Pydantic schemas for business management."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BusinessCreateRequest(BaseModel):
    """Payload to create an additional retail business for the authenticated user."""

    business_name: str = Field(..., min_length=2, max_length=180)
    business_type: str = Field(default="Retail", min_length=2, max_length=100)

    @field_validator("business_name", "business_type")
    @classmethod
    def strip_text(cls, value: str) -> str:
        """Trim surrounding whitespace."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Value must contain at least 2 non-whitespace characters.")
        return cleaned


class BusinessResponse(BaseModel):
    """Business representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    business_name: str
    business_type: Optional[str] = None
    created_at: datetime
