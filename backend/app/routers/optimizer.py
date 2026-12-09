"""REST API router for rule-based Smart Budget Optimizer (read-only recommendations)."""

from datetime import date

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.schemas.campaign import ErrorResponse
from app.schemas.optimizer import (
    OptimizerAllocationSummary,
    OptimizerRecommendationItem,
    OptimizerRecommendationsResponse,
)
from app.services import optimizer_service

router = APIRouter(prefix="/optimizer", tags=["Budget Optimizer"])


@router.get(
    "/recommendations",
    response_model=OptimizerRecommendationsResponse,
    summary="Get rule-based budget recommendations",
    description=(
        "Analyze recorded campaign metrics and return explainable performance scores "
        "and suggested budget reallocations within the existing total budget cap. "
        "Never modifies campaign budgets automatically."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def list_recommendations(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    campaign_id: int | None = Query(None, gt=0, description="Filter by single campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OptimizerRecommendationsResponse:
    """Retrieve rule-based recommendations for the authenticated user's campaigns."""
    return optimizer_service.get_recommendations(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )


@router.get(
    "/allocation-summary",
    response_model=OptimizerAllocationSummary,
    summary="Get budget allocation summary",
    description="Return total current vs. suggested budget and reallocation pool summary.",
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_allocation_summary(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OptimizerAllocationSummary:
    """Retrieve aggregate budget allocation summary for the authenticated user."""
    return optimizer_service.get_allocation_summary(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
    )


@router.get(
    "/recommendations/{campaign_id}",
    response_model=OptimizerRecommendationItem,
    summary="Get recommendation for a single campaign",
    description="Inspect the transparent optimization score and budget suggestion for one campaign.",
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        422: {"model": ErrorResponse, "description": "Invalid parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_campaign_recommendation(
    campaign_id: int = Path(..., gt=0, description="Positive integer campaign ID."),
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OptimizerRecommendationItem:
    """Retrieve budget recommendation for an owned campaign."""
    return optimizer_service.get_campaign_recommendation(
        db,
        campaign_id,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
    )
