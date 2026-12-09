"""Business logic for AdPilot advertising analytics."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.repositories import analytics_repository
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    BudgetSummaryResponse,
    CampaignComparisonItem,
    CampaignComparisonResponse,
    CampaignPerformanceResponse,
    DailyPerformancePoint,
    DateRangeMeta,
    OverspendingCampaignItem,
    PlatformBudgetSummary,
    StatusSummaryItem,
)
from app.services.analytics_calculator import (
    TWO_DP,
    calculate_budget_utilization,
    compute_metric_totals,
)
from app.utils.exceptions import DomainValidationError

OVERSPEND_THRESHOLD_PCT = Decimal("85.00")


def _validate_date_range(start_date: date | None, end_date: date | None) -> DateRangeMeta:
    if start_date is not None and end_date is not None and end_date < start_date:
        raise DomainValidationError("end_date must not be earlier than start_date.")
    return DateRangeMeta(start_date=start_date, end_date=end_date)


def _build_data_source_note(has_rows: bool, includes_simulated: bool) -> str:
    if not has_rows:
        return "No performance metric records matched the selected filters."
    if includes_simulated:
        return "Metrics include simulated advertising performance data (is_simulated=true)."
    return "Metrics calculated from recorded campaign performance data."


def get_analytics_overview(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> AnalyticsOverviewResponse:
    """Compute overview KPIs and ratios across matching campaigns."""
    date_range = _validate_date_range(start_date, end_date)
    rows = analytics_repository.get_campaign_aggregates(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )

    total_campaigns = len(rows)
    active_campaigns = sum(1 for row in rows if row["status"] == "active")
    total_budget = sum(
        (Decimal(row["total_budget"]) for row in rows), Decimal("0.00")
    ).quantize(TWO_DP)

    total_impressions = sum(int(row["impressions"]) for row in rows)
    total_clicks = sum(int(row["clicks"]) for row in rows)
    total_conversions = sum(int(row["conversions"]) for row in rows)
    total_spend = sum((Decimal(row["spend"]) for row in rows), Decimal("0.00"))
    total_revenue = sum((Decimal(row["revenue"]) for row in rows), Decimal("0.00"))
    has_metric_rows = any(int(row["metric_rows"]) > 0 for row in rows)
    includes_simulated = any(bool(row["has_simulated"]) for row in rows)

    totals = compute_metric_totals(
        impressions=total_impressions,
        clicks=total_clicks,
        conversions=total_conversions,
        spend=total_spend,
        revenue=total_revenue if has_metric_rows else None,
    )
    remaining_budget = (total_budget - totals.spend).quantize(TWO_DP)
    utilization_pct = calculate_budget_utilization(totals.spend, total_budget)

    return AnalyticsOverviewResponse(
        total_campaigns=total_campaigns,
        active_campaigns=active_campaigns,
        total_budget=total_budget,
        total_spend=totals.spend,
        remaining_budget=remaining_budget,
        budget_utilization_pct=utilization_pct,
        total_impressions=totals.impressions,
        total_clicks=totals.clicks,
        total_conversions=totals.conversions,
        ctr_pct=totals.ctr_pct,
        cpc=totals.cpc,
        cpa=totals.cpa,
        conversion_rate_pct=totals.conversion_rate_pct,
        revenue=totals.revenue,
        roas=totals.roas,
        roas_available=totals.roas_available,
        roas_note=totals.roas_note,
        includes_simulated_data=includes_simulated,
        data_source_note=_build_data_source_note(has_metric_rows, includes_simulated),
        date_range=date_range,
    )


def get_campaign_performance(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> CampaignPerformanceResponse:
    """Return chronological daily performance metrics and totals."""
    date_range = _validate_date_range(start_date, end_date)
    daily_rows = analytics_repository.get_daily_performance_series(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )

    series: list[DailyPerformancePoint] = []
    for row in daily_rows:
        day_totals = compute_metric_totals(
            impressions=int(row["impressions"]),
            clicks=int(row["clicks"]),
            conversions=int(row["conversions"]),
            spend=Decimal(row["spend"]),
            revenue=Decimal(row["revenue"]),
        )
        series.append(
            DailyPerformancePoint(
                recorded_date=row["recorded_date"],
                impressions=day_totals.impressions,
                clicks=day_totals.clicks,
                spend=day_totals.spend,
                conversions=day_totals.conversions,
                revenue=day_totals.revenue,
                ctr_pct=day_totals.ctr_pct,
                cpc=day_totals.cpc,
                cpa=day_totals.cpa,
                conversion_rate_pct=day_totals.conversion_rate_pct,
                roas=day_totals.roas,
                roas_available=day_totals.roas_available,
                includes_simulated_data=bool(row["has_simulated"]),
            )
        )

    has_rows = len(daily_rows) > 0
    includes_simulated = any(point.includes_simulated_data for point in series)
    totals = compute_metric_totals(
        impressions=sum(point.impressions for point in series),
        clicks=sum(point.clicks for point in series),
        conversions=sum(point.conversions for point in series),
        spend=sum((point.spend for point in series), Decimal("0.00")),
        revenue=sum((point.revenue for point in series), Decimal("0.00"))
        if has_rows
        else None,
    )

    return CampaignPerformanceResponse(
        series=series,
        total_impressions=totals.impressions,
        total_clicks=totals.clicks,
        total_conversions=totals.conversions,
        total_spend=totals.spend,
        revenue=totals.revenue,
        ctr_pct=totals.ctr_pct,
        cpc=totals.cpc,
        cpa=totals.cpa,
        conversion_rate_pct=totals.conversion_rate_pct,
        roas=totals.roas,
        roas_available=totals.roas_available,
        roas_note=totals.roas_note,
        includes_simulated_data=includes_simulated,
        data_source_note=_build_data_source_note(has_rows, includes_simulated),
        date_range=date_range,
    )


def get_campaign_comparison(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_ids: list[int] | None = None,
) -> CampaignComparisonResponse:
    """Return side-by-side calculated performance metrics per campaign."""
    date_range = _validate_date_range(start_date, end_date)
    rows = analytics_repository.get_campaign_aggregates(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_ids=campaign_ids,
    )

    items: list[CampaignComparisonItem] = []
    has_metric_rows = False
    includes_simulated = False

    for row in rows:
        row_has_metrics = int(row["metric_rows"]) > 0
        row_simulated = bool(row["has_simulated"])
        has_metric_rows = has_metric_rows or row_has_metrics
        includes_simulated = includes_simulated or row_simulated

        total_budget = Decimal(row["total_budget"]).quantize(TWO_DP)
        daily_budget = Decimal(row["daily_budget"]).quantize(TWO_DP)
        totals = compute_metric_totals(
            impressions=int(row["impressions"]),
            clicks=int(row["clicks"]),
            conversions=int(row["conversions"]),
            spend=Decimal(row["spend"]),
            revenue=Decimal(row["revenue"]) if row_has_metrics else None,
        )
        remaining_budget = (total_budget - totals.spend).quantize(TWO_DP)
        utilization_pct = calculate_budget_utilization(totals.spend, total_budget)

        items.append(
            CampaignComparisonItem(
                campaign_id=row["campaign_id"],
                campaign_name=row["campaign_name"],
                platform_id=row["platform_id"],
                platform_code=row["platform_code"],
                platform_name=row["platform_name"],
                status=row["status"],
                objective=row["objective"],
                total_budget=total_budget,
                daily_budget=daily_budget,
                spend=totals.spend,
                remaining_budget=remaining_budget,
                budget_utilization_pct=utilization_pct,
                impressions=totals.impressions,
                clicks=totals.clicks,
                conversions=totals.conversions,
                ctr_pct=totals.ctr_pct,
                cpc=totals.cpc,
                cpa=totals.cpa,
                conversion_rate_pct=totals.conversion_rate_pct,
                revenue=totals.revenue,
                roas=totals.roas,
                roas_available=totals.roas_available,
                roas_note=totals.roas_note,
                includes_simulated_data=row_simulated,
            )
        )

    items.sort(key=lambda item: (-item.spend, item.campaign_id))

    return CampaignComparisonResponse(
        campaigns=items,
        includes_simulated_data=includes_simulated,
        data_source_note=_build_data_source_note(has_metric_rows, includes_simulated),
        date_range=date_range,
    )


def get_budget_summary(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> BudgetSummaryResponse:
    """Return budget utilization grouped by platform, status, and overspend risk."""
    date_range = _validate_date_range(start_date, end_date)
    rows = analytics_repository.get_campaign_aggregates(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )

    total_campaigns = len(rows)
    total_budget = Decimal("0.00")
    total_spend = Decimal("0.00")
    has_metric_rows = False
    includes_simulated = False

    platform_buckets: dict[int, dict] = {}
    status_counts: dict[str, int] = defaultdict(int)
    overspending: list[OverspendingCampaignItem] = []

    for row in rows:
        has_metric_rows = has_metric_rows or int(row["metric_rows"]) > 0
        includes_simulated = includes_simulated or bool(row["has_simulated"])

        c_budget = Decimal(row["total_budget"]).quantize(TWO_DP)
        c_spend = Decimal(row["spend"]).quantize(TWO_DP)
        total_budget += c_budget
        total_spend += c_spend

        status_counts[row["status"]] += 1

        pid = int(row["platform_id"])
        if pid not in platform_buckets:
            platform_buckets[pid] = {
                "platform_id": pid,
                "platform_code": row["platform_code"],
                "platform_name": row["platform_name"],
                "campaign_count": 0,
                "active_campaign_count": 0,
                "total_budget": Decimal("0.00"),
                "total_spend": Decimal("0.00"),
            }
        bucket = platform_buckets[pid]
        bucket["campaign_count"] += 1
        if row["status"] == "active":
            bucket["active_campaign_count"] += 1
        bucket["total_budget"] += c_budget
        bucket["total_spend"] += c_spend

        utilization_pct = calculate_budget_utilization(c_spend, c_budget)
        if utilization_pct >= OVERSPEND_THRESHOLD_PCT:
            overspending.append(
                OverspendingCampaignItem(
                    campaign_id=row["campaign_id"],
                    campaign_name=row["campaign_name"],
                    platform_name=row["platform_name"],
                    total_budget=c_budget,
                    total_spend=c_spend,
                    budget_utilization_pct=utilization_pct,
                )
            )

    by_platform = [
        PlatformBudgetSummary(
            platform_id=b["platform_id"],
            platform_code=b["platform_code"],
            platform_name=b["platform_name"],
            campaign_count=b["campaign_count"],
            active_campaign_count=b["active_campaign_count"],
            total_budget=b["total_budget"].quantize(TWO_DP),
            total_spend=b["total_spend"].quantize(TWO_DP),
            remaining_budget=(b["total_budget"] - b["total_spend"]).quantize(TWO_DP),
            budget_utilization_pct=calculate_budget_utilization(
                b["total_spend"], b["total_budget"]
            ),
        )
        for b in sorted(platform_buckets.values(), key=lambda x: x["platform_name"])
    ]

    by_status = [
        StatusSummaryItem(
            status=status_name,
            count=count,
            share_pct=(
                (Decimal(count) / Decimal(total_campaigns) * Decimal("100")).quantize(
                    TWO_DP
                )
                if total_campaigns > 0
                else Decimal("0.00")
            ),
        )
        for status_name, count in sorted(status_counts.items())
    ]

    overspending.sort(key=lambda item: -item.budget_utilization_pct)

    return BudgetSummaryResponse(
        total_campaigns=total_campaigns,
        total_budget=total_budget.quantize(TWO_DP),
        total_spend=total_spend.quantize(TWO_DP),
        remaining_budget=(total_budget - total_spend).quantize(TWO_DP),
        budget_utilization_pct=calculate_budget_utilization(total_spend, total_budget),
        by_platform=by_platform,
        by_status=by_status,
        overspending_campaigns=overspending,
        includes_simulated_data=includes_simulated,
        data_source_note=_build_data_source_note(has_metric_rows, includes_simulated),
        date_range=date_range,
    )
