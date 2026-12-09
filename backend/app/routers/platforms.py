"""REST API router for listing and safely managing advertising platforms."""

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.repositories import platform_repository
from app.schemas.campaign import ErrorResponse
from app.schemas.setting import (
    PlatformListResponse,
    PlatformManagementItem,
    PlatformStatusUpdate,
)
from app.utils.exceptions import ResourceNotFoundError

router = APIRouter(prefix="/platforms", tags=["Platforms"])


@router.get(
    "",
    response_model=PlatformListResponse,
    summary="List advertising platforms",
    description="Retrieve configured advertising platforms from the database with user campaign counts.",
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def list_platforms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlatformListResponse:
    """Return all advertising platforms stored in SQL Server."""
    rows = platform_repository.list_platforms_with_counts(db, user_id=current_user.id)
    items = [PlatformManagementItem(**row) for row in rows]
    return PlatformListResponse(platforms=items, total=len(items))


@router.patch(
    "/{platform_id}",
    response_model=PlatformManagementItem,
    summary="Enable or disable an advertising platform",
    description=(
        "Safely toggle `is_active` for an existing platform without deleting "
        "platforms referenced by campaigns."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Platform not found"},
        422: {"model": ErrorResponse, "description": "Invalid parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def update_platform_status(
    payload: PlatformStatusUpdate,
    platform_id: int = Path(..., gt=0, description="Positive integer platform ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlatformManagementItem:
    """Toggle platform active state safely."""
    updated = platform_repository.update_platform_active_status(
        db,
        platform_id,
        is_active=payload.is_active,
        user_id=current_user.id,
    )
    if updated is None:
        raise ResourceNotFoundError(
            f"Advertising platform with ID {platform_id} was not found."
        )
    return PlatformManagementItem(**updated)
