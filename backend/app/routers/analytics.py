"""REST API router for advertising analytics and performance metrics."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    BudgetSummaryResponse,
    CampaignComparisonResponse,
    CampaignPerformanceResponse,
)
from app.schemas.campaign import ErrorResponse
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/overview",
    response_model=AnalyticsOverviewResponse,
    summary="Get advertising analytics overview",
    description=(
        "Calculate aggregate campaign counts, budget utilization, impressions, clicks, "
        "conversions, CTR, CPC, CPA, conversion rate, revenue, and ROAS."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_overview(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    campaign_id: int | None = Query(None, gt=0, description="Filter by single campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    """Return calculated overview KPIs for the authenticated user's campaigns."""
    return analytics_service.get_analytics_overview(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )


@router.get(
    "/campaign-performance",
    response_model=CampaignPerformanceResponse,
    summary="Get daily campaign performance time series",
    description=(
        "Return chronological daily performance metrics (impressions, clicks, spend, "
        "conversions, revenue, CTR, CPC, CPA, conversion rate, ROAS) and period totals."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_campaign_performance(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    campaign_id: int | None = Query(None, gt=0, description="Filter by single campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignPerformanceResponse:
    """Return daily performance time-series data for the authenticated user."""
    return analytics_service.get_campaign_performance(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )


@router.get(
    "/campaign-comparison",
    response_model=CampaignComparisonResponse,
    summary="Compare performance across campaigns",
    description=(
        "Return per-campaign aggregated performance metrics, budget utilization, "
        "CTR, CPC, CPA, conversion rate, and ROAS."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_campaign_comparison(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    campaign_ids: list[int] | None = Query(
        None,
        description="Optional list of campaign IDs to compare.",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignComparisonResponse:
    """Compare calculated advertising metrics across the authenticated user's campaigns."""
    return analytics_service.get_campaign_comparison(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_ids=campaign_ids,
    )


@router.get(
    "/budget-summary",
    response_model=BudgetSummaryResponse,
    summary="Get budget utilization and overspend summary",
    description=(
        "Return total budget, spend, remaining budget, platform breakdown, "
        "campaign status counts, and campaigns at or above 85% utilization."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_budget_summary(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    campaign_id: int | None = Query(None, gt=0, description="Filter by single campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetSummaryResponse:
    """Return budget allocation, spend, and overspend risk summary for the authenticated user."""
    return analytics_service.get_budget_summary(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
