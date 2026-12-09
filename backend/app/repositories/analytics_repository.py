"""SQLAlchemy 2.0 aggregation queries for advertising analytics."""

from datetime import date
from decimal import Decimal

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.models import AdvertisingPlatform, Campaign, CampaignPerformanceMetric


def _build_campaign_filters(
    *,
    user_id: int | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
    campaign_ids: list[int] | None = None,
) -> list:
    filters = []
    if user_id is not None:
        filters.append(Campaign.user_id == user_id)

    if platform_id is not None:
        filters.append(Campaign.platform_id == platform_id)

    if platform:
        cleaned = platform.strip().lower()
        if cleaned:
            filters.append(
                or_(
                    func.lower(AdvertisingPlatform.code) == cleaned,
                    func.lower(AdvertisingPlatform.name) == cleaned,
                )
            )

    if campaign_id is not None:
        filters.append(Campaign.id == campaign_id)

    if campaign_ids:
        filters.append(Campaign.id.in_(campaign_ids))

    return filters


def _build_metric_date_filters(
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list:
    filters = []
    if start_date is not None:
        filters.append(CampaignPerformanceMetric.recorded_date >= start_date)
    if end_date is not None:
        filters.append(CampaignPerformanceMetric.recorded_date <= end_date)
    return filters


def get_campaign_aggregates(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
    campaign_ids: list[int] | None = None,
) -> list[dict]:
    """Return one aggregated metric row per matching campaign in a single query."""
    metric_filters = _build_metric_date_filters(start_date=start_date, end_date=end_date)
    join_condition = and_(
        CampaignPerformanceMetric.campaign_id == Campaign.id,
        *metric_filters,
    )

    simulated_flag = func.max(
        case((CampaignPerformanceMetric.is_simulated.is_(True), 1), else_=0)
    )

    stmt = (
        select(
            Campaign.id.label("campaign_id"),
            Campaign.name.label("campaign_name"),
            Campaign.status.label("status"),
            Campaign.objective.label("objective"),
            Campaign.total_budget.label("total_budget"),
            Campaign.daily_budget.label("daily_budget"),
            Campaign.start_date.label("start_date"),
            Campaign.end_date.label("end_date"),
            AdvertisingPlatform.id.label("platform_id"),
            AdvertisingPlatform.code.label("platform_code"),
            AdvertisingPlatform.name.label("platform_name"),
            func.count(CampaignPerformanceMetric.id).label("metric_rows"),
            func.coalesce(func.sum(CampaignPerformanceMetric.impressions), 0).label(
                "impressions"
            ),
            func.coalesce(func.sum(CampaignPerformanceMetric.clicks), 0).label("clicks"),
            func.coalesce(func.sum(CampaignPerformanceMetric.conversions), 0).label(
                "conversions"
            ),
            func.coalesce(
                func.sum(CampaignPerformanceMetric.spend), Decimal("0.00")
            ).label("spend"),
            func.coalesce(
                func.sum(CampaignPerformanceMetric.simulated_revenue), Decimal("0.00")
            ).label("revenue"),
            func.coalesce(simulated_flag, 0).label("has_simulated"),
        )
        .select_from(Campaign)
        .join(AdvertisingPlatform, Campaign.platform_id == AdvertisingPlatform.id)
        .outerjoin(CampaignPerformanceMetric, join_condition)
    )

    campaign_filters = _build_campaign_filters(
        user_id=user_id,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
        campaign_ids=campaign_ids,
    )
    if campaign_filters:
        stmt = stmt.where(*campaign_filters)

    stmt = stmt.group_by(
        Campaign.id,
        Campaign.name,
        Campaign.status,
        Campaign.objective,
        Campaign.total_budget,
        Campaign.daily_budget,
        Campaign.start_date,
        Campaign.end_date,
        AdvertisingPlatform.id,
        AdvertisingPlatform.code,
        AdvertisingPlatform.name,
    ).order_by(Campaign.id.asc())

    rows = db.execute(stmt).mappings().all()
    return [dict(row) for row in rows]


def get_daily_performance_series(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> list[dict]:
    """Return daily aggregated performance time series ordered chronologically."""
    simulated_flag = func.max(
        case((CampaignPerformanceMetric.is_simulated.is_(True), 1), else_=0)
    )

    stmt = (
        select(
            CampaignPerformanceMetric.recorded_date.label("recorded_date"),
            func.coalesce(func.sum(CampaignPerformanceMetric.impressions), 0).label(
                "impressions"
            ),
            func.coalesce(func.sum(CampaignPerformanceMetric.clicks), 0).label("clicks"),
            func.coalesce(func.sum(CampaignPerformanceMetric.conversions), 0).label(
                "conversions"
            ),
            func.coalesce(
                func.sum(CampaignPerformanceMetric.spend), Decimal("0.00")
            ).label("spend"),
            func.coalesce(
                func.sum(CampaignPerformanceMetric.simulated_revenue), Decimal("0.00")
            ).label("revenue"),
            func.coalesce(simulated_flag, 0).label("has_simulated"),
        )
        .select_from(CampaignPerformanceMetric)
        .join(Campaign, CampaignPerformanceMetric.campaign_id == Campaign.id)
        .join(AdvertisingPlatform, Campaign.platform_id == AdvertisingPlatform.id)
    )

    filters = [
        *_build_metric_date_filters(start_date=start_date, end_date=end_date),
        *_build_campaign_filters(
            user_id=user_id,
            platform_id=platform_id,
            platform=platform,
            campaign_id=campaign_id,
        ),
    ]
    if filters:
        stmt = stmt.where(*filters)

    stmt = stmt.group_by(CampaignPerformanceMetric.recorded_date).order_by(
        CampaignPerformanceMetric.recorded_date.asc()
    )

    rows = db.execute(stmt).mappings().all()
    return [dict(row) for row in rows]
