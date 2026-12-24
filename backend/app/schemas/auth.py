"""Pydantic schemas for authentication and user profile payloads."""

import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class BusinessSummary(BaseModel):
    """Compact business summary attached to authenticated user profile."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_name: str
    business_type: Optional[str] = None
    created_at: datetime


class UserResponse(BaseModel):
    """Public user representation (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    created_at: datetime


class UserWithBusinessesResponse(UserResponse):
    """Authenticated user profile including owned businesses."""

    businesses: List[BusinessSummary] = []


class SendOtpRequest(BaseModel):
    """Registration details submitted to request an email verification OTP."""

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    business_name: str = Field(default="My Retail Store", min_length=2, max_length=180)
    business_type: str = Field(default="Retail", min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)
    accept_terms: bool = Field(...)

    @field_validator("full_name", "business_name", "business_type")
    @classmethod
    def strip_text(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank strings."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Value must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email address to lowercase."""
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        """Enforce minimum complexity (letter + digit)."""
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError(
                "Password must contain at least one letter and one number."
            )
        return value

    @field_validator("accept_terms")
    @classmethod
    def validate_terms_accepted(cls, value: bool) -> bool:
        """Ensure terms and conditions are explicitly accepted."""
        if not value:
            raise ValueError("You must accept the Terms and Conditions to register.")
        return value


class SendOtpResponse(BaseModel):
    """Response returned after sending a registration OTP email."""

    message: str
    email: EmailStr
    expires_in_seconds: int
    resend_cooldown_seconds: int


class VerifyOtpRequest(BaseModel):
    """Payload to verify a 6-digit email OTP."""

    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email address to lowercase."""
        return str(value).strip().lower()

    @field_validator("otp")
    @classmethod
    def validate_otp_digits(cls, value: str) -> str:
        """Ensure OTP is exactly 6 numeric digits."""
        cleaned = value.strip()
        if not re.fullmatch(r"\d{6}", cleaned):
            raise ValueError("OTP must be a 6-digit numeric code.")
        return cleaned


class VerifyOtpResponse(BaseModel):
    """Response returned after successful OTP verification."""

    message: str
    verified: bool
    verification_token: str
    email: EmailStr


class RegisterRequest(BaseModel):
    """Final registration payload requiring a verified OTP token."""

    email: EmailStr
    verification_token: str = Field(..., min_length=16, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email address to lowercase."""
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    """Email/password authentication payload."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email address to lowercase."""
        return str(value).strip().lower()


class TokenResponse(BaseModel):
    """JWT access token response returned on login and registration."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserWithBusinessesResponse


class LogoutResponse(BaseModel):
    """Confirmation message returned on logout."""

    message: str
