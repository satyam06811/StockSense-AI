"""Authentication endpoints: OTP verification, register, login, profile, and logout."""

import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_otp_code,
    generate_verification_token,
    hash_otp_value,
    hash_password,
    verify_otp_hash,
    verify_password,
)
from app.models.business import Business
from app.models.pending_registration import PendingRegistration
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    SendOtpRequest,
    SendOtpResponse,
    TokenResponse,
    UserWithBusinessesResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.services.email_service import EmailDeliveryError, send_otp_email

router = APIRouter()


def _as_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _cleanup_expired_pending(db: Session, now: datetime) -> None:
    """Remove stale expired pending registration records."""
    cutoff = now - timedelta(hours=24)
    db.execute(
        delete(PendingRegistration)
        .where(PendingRegistration.expires_at < cutoff)
        .execution_options(synchronize_session=False)
    )


def _build_token_response(user: User, remember_me: bool = False) -> TokenResponse:
    """Create JWT access token payload for an authenticated user."""
    expire_minutes = (
        settings.REMEMBER_ME_EXPIRE_MINUTES
        if remember_me
        else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    access_token = create_access_token(
        subject=user.id,
        expires_delta=timedelta(minutes=expire_minutes),
        extra_claims={"email": user.email},
    )
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expire_minutes * 60,
        user=UserWithBusinessesResponse.model_validate(user),
    )


@router.post(
    "/send-otp",
    response_model=SendOtpResponse,
    status_code=status.HTTP_200_OK,
    summary="Send 6-digit registration verification OTP to email",
)
def send_otp(
    payload: SendOtpRequest,
    db: Session = Depends(get_db),
) -> SendOtpResponse:
    """Validate registration details, generate a 6-digit OTP, and email it."""
    now = datetime.now(timezone.utc)

    try:
        existing_user = db.scalar(select(User).where(User.email == payload.email))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable while checking account status.",
        ) from exc

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    try:
        _cleanup_expired_pending(db, now)
        pending = db.scalar(
            select(PendingRegistration).where(
                PendingRegistration.email == payload.email
            )
        )
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable while preparing verification.",
        ) from exc

    if pending is not None:
        seconds_since_last = (now - _as_utc(pending.last_sent_at)).total_seconds()
        if seconds_since_last < settings.OTP_RESEND_COOLDOWN_SECONDS:
            wait_seconds = max(
                1, math.ceil(settings.OTP_RESEND_COOLDOWN_SECONDS - seconds_since_last)
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait_seconds} seconds before requesting a new OTP.",
            )

        window_delta = timedelta(minutes=settings.OTP_RATE_LIMIT_WINDOW_MINUTES)
        if now - _as_utc(pending.rate_limit_window_start) <= window_delta:
            if pending.send_count >= settings.OTP_RATE_LIMIT_MAX_SENDS:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many OTP requests for this email. Please try again later.",
                )
            next_send_count = pending.send_count + 1
            next_window_start = _as_utc(pending.rate_limit_window_start)
        else:
            next_send_count = 1
            next_window_start = now
    else:
        next_send_count = 1
        next_window_start = now

    otp_code = generate_otp_code()
    otp_hash = hash_otp_value(payload.email, otp_code)
    password_hash = hash_password(payload.password)
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    if pending is None:
        pending = PendingRegistration(
            email=payload.email,
            full_name=payload.full_name,
            business_name=payload.business_name,
            business_type=payload.business_type,
            password_hash=password_hash,
            accept_terms=payload.accept_terms,
            otp_hash=otp_hash,
            attempts=0,
            is_verified=False,
            verification_token_hash=None,
            expires_at=expires_at,
            last_sent_at=now,
            send_count=next_send_count,
            rate_limit_window_start=next_window_start,
        )
        db.add(pending)
    else:
        pending.full_name = payload.full_name
        pending.business_name = payload.business_name
        pending.business_type = payload.business_type
        pending.password_hash = password_hash
        pending.accept_terms = payload.accept_terms
        pending.otp_hash = otp_hash
        pending.attempts = 0
        pending.is_verified = False
        pending.verification_token_hash = None
        pending.expires_at = expires_at
        pending.last_sent_at = now
        pending.send_count = next_send_count
        pending.rate_limit_window_start = next_window_start

    try:
        db.flush()
        send_otp_email(
            recipient_email=payload.email,
            full_name=payload.full_name,
            otp_code=otp_code,
        )
        db.commit()
    except EmailDeliveryError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A verification request for this email is already in progress.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable while saving OTP verification.",
        ) from exc

    return SendOtpResponse(
        message="Verification code sent to your email.",
        email=payload.email,
        expires_in_seconds=settings.OTP_EXPIRE_MINUTES * 60,
        resend_cooldown_seconds=settings.OTP_RESEND_COOLDOWN_SECONDS,
    )


@router.post(
    "/verify-otp",
    response_model=VerifyOtpResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify 6-digit registration OTP",
)
def verify_otp(
    payload: VerifyOtpRequest,
    db: Session = Depends(get_db),
) -> VerifyOtpResponse:
    """Verify the 6-digit OTP and issue a single-use verification token."""
    now = datetime.now(timezone.utc)

    try:
        pending = db.scalar(
            select(PendingRegistration).where(
                PendingRegistration.email == payload.email
            )
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable during OTP verification.",
        ) from exc

    if pending is None or not pending.otp_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP. Please request a verification code first.",
        )

    if pending.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum verification attempts exceeded. Please request a new OTP.",
        )

    if _as_utc(pending.expires_at) < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP expired. Request a new code.",
        )

    if not verify_otp_hash(payload.email, payload.otp, pending.otp_hash):
        pending.attempts += 1
        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()
        if pending.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum verification attempts exceeded. Please request a new OTP.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP. Please try again.",
        )

    verification_token = generate_verification_token()
    pending.is_verified = True
    pending.otp_hash = ""
    pending.verification_token_hash = hash_otp_value(
        payload.email, verification_token
    )
    pending.expires_at = now + timedelta(minutes=10)

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable while finalizing OTP verification.",
        ) from exc

    return VerifyOtpResponse(
        message="Email verified successfully.",
        verified=True,
        verification_token=verification_token,
        email=payload.email,
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Complete registration after OTP verification",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Create a user account and initial business only after OTP verification."""
    now = datetime.now(timezone.utc)

    existing_user = db.scalar(select(User).where(User.email == payload.email))
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    pending = db.scalar(
        select(PendingRegistration).where(
            PendingRegistration.email == payload.email
        )
    )
    if (
        pending is None
        or not pending.is_verified
        or _as_utc(pending.expires_at) < now
        or not verify_otp_hash(
            payload.email,
            payload.verification_token,
            pending.verification_token_hash or "",
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email verification is required or has expired. Please verify your OTP first.",
        )

    user = User(
        full_name=pending.full_name,
        email=pending.email,
        password_hash=pending.password_hash,
    )
    business = Business(
        business_name=pending.business_name,
        business_type=pending.business_type,
        owner=user,
    )

    try:
        db.add(user)
        db.add(business)
        db.delete(pending)
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable during registration.",
        ) from exc

    hydrated_user = db.scalar(
        select(User)
        .options(selectinload(User.businesses))
        .where(User.id == user.id)
    )
    return _build_token_response(hydrated_user or user, remember_me=False)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT token",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an existing user via email and password."""
    try:
        user = db.scalar(
            select(User)
            .options(selectinload(User.businesses))
            .where(User.email == payload.email)
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable during login.",
        ) from exc

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _build_token_response(user, remember_me=payload.remember_me)


@router.get(
    "/me",
    response_model=UserWithBusinessesResponse,
    summary="Get authenticated user profile",
)
def get_me(
    current_user: User = Depends(get_current_user),
) -> UserWithBusinessesResponse:
    """Return the currently authenticated user's profile and owned businesses."""
    return UserWithBusinessesResponse.model_validate(current_user)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Acknowledge client logout",
)
def logout(
    _current_user: User = Depends(get_current_user),
) -> LogoutResponse:
    """Confirm logout for authenticated client session cleanup."""
    return LogoutResponse(message="Successfully logged out.")
