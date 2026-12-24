"""Protected business endpoints scoped strictly to the authenticated user."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_owned_business
from app.models.business import Business
from app.models.user import User
from app.schemas.business import BusinessCreateRequest, BusinessResponse

router = APIRouter()


@router.get(
    "",
    response_model=List[BusinessResponse],
    summary="List businesses owned by the current user",
)
def list_my_businesses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[BusinessResponse]:
    """Return only retail businesses belonging to the authenticated user."""
    businesses = db.scalars(
        select(Business)
        .where(Business.user_id == current_user.id)
        .order_by(Business.created_at.asc())
    ).all()
    return [BusinessResponse.model_validate(biz) for biz in businesses]


@router.post(
    "",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an additional business for the current user",
)
def create_business(
    payload: BusinessCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BusinessResponse:
    """Create a new retail business owned by the authenticated user."""
    business = Business(
        user_id=current_user.id,
        business_name=payload.business_name,
        business_type=payload.business_type,
    )
    try:
        db.add(business)
        db.commit()
        db.refresh(business)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to create business record.",
        ) from exc
    return BusinessResponse.model_validate(business)


@router.get(
    "/{business_id}",
    response_model=BusinessResponse,
    summary="Get an owned business by ID",
)
def get_business_detail(
    business: Business = Depends(get_owned_business),
) -> BusinessResponse:
    """Return details for a business owned by the authenticated user."""
    return BusinessResponse.model_validate(business)
