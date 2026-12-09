"""Business logic for managing advertising campaigns."""

import math

from sqlalchemy.orm import Session

from app.models import AdvertisingPlatform, Campaign
from app.repositories import campaign_repository
from app.schemas.campaign import (
    CampaignCreate,
    CampaignListResponse,
    CampaignResponse,
    CampaignUpdate,
    PaginationMeta,
)
from app.utils.exceptions import DomainValidationError, ResourceNotFoundError


def _require_active_platform(db: Session, platform_id: int) -> AdvertisingPlatform:
    """Ensure the target platform exists and is active."""
    platform = campaign_repository.get_platform_by_id(db, platform_id)
    if platform is None:
        raise ResourceNotFoundError(
            f"Advertising platform with ID {platform_id} was not found."
        )
    if not platform.is_active:
        raise DomainValidationError(
            f"Advertising platform '{platform.name}' is inactive and cannot be used."
        )
    return platform


def create_campaign(db: Session, payload: CampaignCreate, *, user_id: int) -> Campaign:
    """Validate business rules and create a new campaign owned by user_id."""
    _require_active_platform(db, payload.platform_id)

    campaign = Campaign(
        user_id=user_id,
        name=payload.name,
        platform_id=payload.platform_id,
        objective=payload.objective,
        status=payload.status,
        total_budget=payload.total_budget,
        daily_budget=payload.daily_budget,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    return campaign_repository.create_campaign(db, campaign)


def list_campaigns(
    db: Session,
    *,
    user_id: int,
    page: int = 1,
    page_size: int = 10,
    platform_id: int | None = None,
    platform: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> CampaignListResponse:
    """Retrieve paginated campaigns owned by user_id with optional filtering."""
    items, total = campaign_repository.list_campaigns(
        db,
        user_id=user_id,
        page=page,
        page_size=page_size,
        platform_id=platform_id,
        platform=platform,
        status=status,
        search=search,
    )

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    pagination = PaginationMeta(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1 and total_pages > 0,
    )
    return CampaignListResponse(
        items=[CampaignResponse.model_validate(item) for item in items],
        pagination=pagination,
    )


def get_campaign(db: Session, campaign_id: int, *, user_id: int) -> Campaign:
    """Retrieve a single campaign owned by user_id or raise ResourceNotFoundError."""
    campaign = campaign_repository.get_campaign_by_id(db, campaign_id, user_id=user_id)
    if campaign is None:
        raise ResourceNotFoundError(f"Campaign with ID {campaign_id} was not found.")
    return campaign


def update_campaign(
    db: Session,
    campaign_id: int,
    payload: CampaignUpdate,
    *,
    user_id: int,
) -> Campaign:
    """Validate updates against existing owned campaign and persist changes."""
    campaign = get_campaign(db, campaign_id, user_id=user_id)

    if payload.platform_id is not None:
        _require_active_platform(db, payload.platform_id)
        campaign.platform_id = payload.platform_id

    if payload.name is not None:
        campaign.name = payload.name
    if payload.objective is not None:
        campaign.objective = payload.objective
    if payload.status is not None:
        campaign.status = payload.status
    if payload.total_budget is not None:
        campaign.total_budget = payload.total_budget
    if payload.daily_budget is not None:
        campaign.daily_budget = payload.daily_budget
    if payload.start_date is not None:
        campaign.start_date = payload.start_date
    if payload.end_date is not None:
        campaign.end_date = payload.end_date

    # Enforce cross-field consistency after merging partial updates
    if campaign.daily_budget > campaign.total_budget:
        raise DomainValidationError("Daily budget must not exceed total budget.")
    if campaign.end_date < campaign.start_date:
        raise DomainValidationError("End date must not be earlier than start date.")

    return campaign_repository.save_campaign(db, campaign)


def delete_campaign(db: Session, campaign_id: int, *, user_id: int) -> None:
    """Delete an owned campaign or raise ResourceNotFoundError."""
    campaign = get_campaign(db, campaign_id, user_id=user_id)
    campaign_repository.delete_campaign(db, campaign)
