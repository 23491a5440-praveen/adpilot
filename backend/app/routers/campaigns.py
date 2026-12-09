"""REST API router for advertising campaign management."""

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.schemas.campaign import (
    CampaignCreate,
    CampaignListResponse,
    CampaignResponse,
    CampaignStatus,
    CampaignUpdate,
    ErrorResponse,
)
from app.services import campaign_service

router = APIRouter(prefix="/campaigns", tags=["Campaigns"])


@router.post(
    "",
    response_model=CampaignResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new advertising campaign",
    description=(
        "Create a new advertising campaign for an active platform. "
        "Validates budgets, date ranges, objective, status, and platform availability."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Platform not found"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def create_campaign(
    payload: CampaignCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    """Create a campaign owned by the authenticated user."""
    campaign = campaign_service.create_campaign(db, payload, user_id=current_user.id)
    return CampaignResponse.model_validate(campaign)


@router.get(
    "",
    response_model=CampaignListResponse,
    status_code=status.HTTP_200_OK,
    summary="List advertising campaigns",
    description=(
        "Retrieve campaigns with pagination, optional filtering by platform "
        "(ID or platform code/name) and status, and case-insensitive name search."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        422: {"model": ErrorResponse, "description": "Invalid query parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def list_campaigns(
    page: int = Query(1, ge=1, description="1-based page number."),
    page_size: int = Query(10, ge=1, le=100, description="Items per page (1-100)."),
    platform_id: int | None = Query(
        None, gt=0, description="Filter by advertising platform ID."
    ),
    platform: str | None = Query(
        None,
        description="Filter by platform code or name (e.g. google_ads, instagram, youtube).",
    ),
    campaign_status: CampaignStatus | None = Query(
        None,
        alias="status",
        description="Filter by campaign status (draft, active, paused, completed).",
    ),
    search: str | None = Query(
        None,
        max_length=150,
        description="Case-insensitive substring search on campaign name.",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignListResponse:
    """Return paginated campaigns owned by the authenticated user."""
    return campaign_service.list_campaigns(
        db,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        platform_id=platform_id,
        platform=platform,
        status=campaign_status,
        search=search,
    )


@router.get(
    "/{campaign_id}",
    response_model=CampaignResponse,
    status_code=status.HTTP_200_OK,
    summary="Get campaign details",
    description="Retrieve a single campaign by ID along with its platform information.",
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        422: {"model": ErrorResponse, "description": "Invalid campaign ID"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_campaign(
    campaign_id: int = Path(..., gt=0, description="Positive integer campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    """Retrieve a single owned campaign or return HTTP 404."""
    campaign = campaign_service.get_campaign(db, campaign_id, user_id=current_user.id)
    return CampaignResponse.model_validate(campaign)


@router.put(
    "/{campaign_id}",
    response_model=CampaignResponse,
    status_code=status.HTTP_200_OK,
    summary="Update an existing campaign",
    description=(
        "Update one or more fields of an existing campaign. "
        "Re-validates cross-field budget and date constraints after merging updates."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign or platform not found"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def update_campaign(
    payload: CampaignUpdate,
    campaign_id: int = Path(..., gt=0, description="Positive integer campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    """Update an owned campaign by ID and return the updated resource."""
    campaign = campaign_service.update_campaign(
        db, campaign_id, payload, user_id=current_user.id
    )
    return CampaignResponse.model_validate(campaign)


@router.delete(
    "/{campaign_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a campaign",
    description=(
        "Delete an existing campaign by ID. Related metrics, recommendations, "
        "and alerts are removed via database cascade relationships."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        422: {"model": ErrorResponse, "description": "Invalid campaign ID"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def delete_campaign(
    campaign_id: int = Path(..., gt=0, description="Positive integer campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an owned campaign and return HTTP 204 No Content."""
    campaign_service.delete_campaign(db, campaign_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
