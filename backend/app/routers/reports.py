"""REST API router for Reports and CSV exports."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.schemas.campaign import ErrorResponse
from app.schemas.report import ReportsSummaryResponse
from app.services import reports_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get(
    "/summary",
    response_model=ReportsSummaryResponse,
    summary="Get campaign, platform, and spending reports",
    description=(
        "Return structured campaign performance, cross-platform comparison, "
        "and spending breakdown reports from stored database metrics."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_reports_summary(
    start_date: date | None = Query(None, description="Inclusive metric start date (YYYY-MM-DD)."),
    end_date: date | None = Query(None, description="Inclusive metric end date (YYYY-MM-DD)."),
    platform_id: int | None = Query(None, gt=0, description="Filter by platform ID."),
    platform: str | None = Query(None, description="Filter by platform code or name."),
    campaign_id: int | None = Query(None, gt=0, description="Filter by single campaign ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportsSummaryResponse:
    """Retrieve campaign, platform, and spending reports for the authenticated user."""
    return reports_service.get_reports_summary(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )


def _csv_response(csv_text: str, filename: str) -> Response:
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/export/campaigns.csv",
    summary="Download campaign performance CSV",
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def export_campaigns_csv(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    platform_id: int | None = Query(None, gt=0),
    platform: str | None = Query(None),
    campaign_id: int | None = Query(None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export campaign performance report as RFC-4180 CSV."""
    csv_text, filename = reports_service.generate_campaigns_csv(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
    return _csv_response(csv_text, filename)


@router.get(
    "/export/platforms.csv",
    summary="Download platform performance CSV",
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def export_platforms_csv(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    platform_id: int | None = Query(None, gt=0),
    platform: str | None = Query(None),
    campaign_id: int | None = Query(None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export platform performance report as RFC-4180 CSV."""
    csv_text, filename = reports_service.generate_platforms_csv(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
    return _csv_response(csv_text, filename)


@router.get(
    "/export/spending.csv",
    summary="Download spending summary CSV",
    responses={
        422: {"model": ErrorResponse, "description": "Invalid filter parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def export_spending_csv(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    platform_id: int | None = Query(None, gt=0),
    platform: str | None = Query(None),
    campaign_id: int | None = Query(None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export spending summary report as RFC-4180 CSV."""
    csv_text, filename = reports_service.generate_spending_csv(
        db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
    return _csv_response(csv_text, filename)
