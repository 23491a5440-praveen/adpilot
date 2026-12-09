"""Business logic and RFC-4180 CSV generation for AdPilot Reports."""

import csv
from datetime import date
from decimal import Decimal
import io

from sqlalchemy.orm import Session

from app.repositories import analytics_repository
from app.schemas.analytics import CampaignComparisonItem, DateRangeMeta
from app.schemas.report import (
    CampaignSpendingItem,
    DailySpendingPoint,
    PlatformReportItem,
    PlatformSpendingItem,
    ReportsSummaryResponse,
    SpendingReportSummary,
)
from app.services.analytics_calculator import (
    TWO_DP,
    calculate_budget_utilization,
    compute_metric_totals,
)
from app.utils.exceptions import DomainValidationError


def _validate_date_range(start_date: date | None, end_date: date | None) -> DateRangeMeta:
    if start_date is not None and end_date is not None and end_date < start_date:
        raise DomainValidationError("end_date must not be earlier than start_date.")
    return DateRangeMeta(start_date=start_date, end_date=end_date)


def _format_date_label(start_date: date | None, end_date: date | None) -> str:
    if start_date and end_date:
        return f"{start_date.isoformat()}_to_{end_date.isoformat()}"
    if start_date:
        return f"from_{start_date.isoformat()}"
    if end_date:
        return f"until_{end_date.isoformat()}"
    return "all_dates"


def get_reports_summary(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> ReportsSummaryResponse:
    """Build campaign, platform, and spending reports from stored DB metrics."""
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
    daily_rows = analytics_repository.get_daily_performance_series(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )

    campaign_reports: list[CampaignComparisonItem] = []
    platform_buckets: dict[int, dict] = {}
    has_metric_rows = False
    includes_simulated = False

    total_budget = Decimal("0.00")
    total_spend = Decimal("0.00")

    for row in rows:
        row_has_metrics = int(row["metric_rows"]) > 0
        row_simulated = bool(row["has_simulated"])
        has_metric_rows = has_metric_rows or row_has_metrics
        includes_simulated = includes_simulated or row_simulated

        c_budget = Decimal(row["total_budget"]).quantize(TWO_DP)
        c_daily = Decimal(row["daily_budget"]).quantize(TWO_DP)
        totals = compute_metric_totals(
            impressions=int(row["impressions"]),
            clicks=int(row["clicks"]),
            conversions=int(row["conversions"]),
            spend=Decimal(row["spend"]),
            revenue=Decimal(row["revenue"]) if row_has_metrics else None,
        )
        c_remaining = (c_budget - totals.spend).quantize(TWO_DP)
        c_util = calculate_budget_utilization(totals.spend, c_budget)

        total_budget += c_budget
        total_spend += totals.spend

        campaign_reports.append(
            CampaignComparisonItem(
                campaign_id=row["campaign_id"],
                campaign_name=row["campaign_name"],
                platform_id=row["platform_id"],
                platform_code=row["platform_code"],
                platform_name=row["platform_name"],
                status=row["status"],
                objective=row["objective"],
                total_budget=c_budget,
                daily_budget=c_daily,
                spend=totals.spend,
                remaining_budget=c_remaining,
                budget_utilization_pct=c_util,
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
                "impressions": 0,
                "clicks": 0,
                "conversions": 0,
                "revenue": Decimal("0.00"),
                "has_metrics": False,
            }
        bucket = platform_buckets[pid]
        bucket["campaign_count"] += 1
        if row["status"] == "active":
            bucket["active_campaign_count"] += 1
        bucket["total_budget"] += c_budget
        bucket["total_spend"] += totals.spend
        bucket["impressions"] += totals.impressions
        bucket["clicks"] += totals.clicks
        bucket["conversions"] += totals.conversions
        bucket["revenue"] += totals.revenue
        bucket["has_metrics"] = bucket["has_metrics"] or row_has_metrics

    campaign_reports.sort(key=lambda c: (-c.spend, c.campaign_id))

    platform_reports: list[PlatformReportItem] = []
    spending_by_platform: list[PlatformSpendingItem] = []

    for b in sorted(platform_buckets.values(), key=lambda x: x["platform_name"]):
        p_budget = b["total_budget"].quantize(TWO_DP)
        p_spend = b["total_spend"].quantize(TWO_DP)
        p_remaining = (p_budget - p_spend).quantize(TWO_DP)
        p_util = calculate_budget_utilization(p_spend, p_budget)
        p_totals = compute_metric_totals(
            impressions=b["impressions"],
            clicks=b["clicks"],
            conversions=b["conversions"],
            spend=p_spend,
            revenue=b["revenue"] if b["has_metrics"] else None,
        )

        platform_reports.append(
            PlatformReportItem(
                platform_id=b["platform_id"],
                platform_code=b["platform_code"],
                platform_name=b["platform_name"],
                campaign_count=b["campaign_count"],
                active_campaign_count=b["active_campaign_count"],
                total_budget=p_budget,
                total_spend=p_spend,
                remaining_budget=p_remaining,
                budget_utilization_pct=p_util,
                impressions=p_totals.impressions,
                clicks=p_totals.clicks,
                conversions=p_totals.conversions,
                ctr_pct=p_totals.ctr_pct,
                cpc=p_totals.cpc,
                cpa=p_totals.cpa,
                conversion_rate_pct=p_totals.conversion_rate_pct,
                revenue=p_totals.revenue,
                roas=p_totals.roas,
                roas_available=p_totals.roas_available,
                roas_note=p_totals.roas_note,
            )
        )

        spending_by_platform.append(
            PlatformSpendingItem(
                platform_id=b["platform_id"],
                platform_code=b["platform_code"],
                platform_name=b["platform_name"],
                total_budget=p_budget,
                total_spend=p_spend,
                remaining_budget=p_remaining,
                budget_utilization_pct=p_util,
            )
        )

    spending_by_campaign = [
        CampaignSpendingItem(
            campaign_id=c.campaign_id,
            campaign_name=c.campaign_name,
            platform_name=c.platform_name,
            status=c.status,
            total_budget=c.total_budget,
            total_spend=c.spend,
            remaining_budget=c.remaining_budget,
            budget_utilization_pct=c.budget_utilization_pct,
        )
        for c in campaign_reports
    ]

    daily_trend = [
        DailySpendingPoint(
            recorded_date=d["recorded_date"],
            spend=Decimal(d["spend"]).quantize(TWO_DP),
            impressions=int(d["impressions"]),
            clicks=int(d["clicks"]),
            conversions=int(d["conversions"]),
        )
        for d in daily_rows
    ]

    note = (
        "No performance metric records matched the selected filters."
        if not has_metric_rows
        else (
            "Report figures include simulated advertising data (is_simulated=true)."
            if includes_simulated
            else "Report figures calculated from recorded campaign performance data."
        )
    )

    spending_report = SpendingReportSummary(
        total_budget=total_budget.quantize(TWO_DP),
        total_spend=total_spend.quantize(TWO_DP),
        remaining_budget=(total_budget - total_spend).quantize(TWO_DP),
        budget_utilization_pct=calculate_budget_utilization(total_spend, total_budget),
        by_platform=spending_by_platform,
        by_campaign=spending_by_campaign,
        daily_trend=daily_trend,
    )

    return ReportsSummaryResponse(
        campaign_reports=campaign_reports,
        platform_reports=platform_reports,
        spending_report=spending_report,
        includes_simulated_data=includes_simulated,
        data_source_note=note,
        date_range=date_range,
    )


def _csv_num(value: Decimal | None) -> str:
    return "" if value is None else f"{value:.2f}"


def generate_campaigns_csv(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> tuple[str, str]:
    """Generate Campaign Performance CSV content and filename."""
    report = get_reports_summary(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
    range_label = _format_date_label(start_date, end_date)
    filename = f"adpilot_campaign_performance_{range_label}.csv"

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "campaign_id",
            "campaign_name",
            "platform",
            "status",
            "total_budget",
            "total_spend",
            "remaining_budget",
            "budget_utilization_pct",
            "impressions",
            "clicks",
            "conversions",
            "ctr_pct",
            "cpc",
            "cpa",
            "conversion_rate_pct",
            "revenue",
            "roas",
            "roas_status",
            "is_simulated",
            "date_range",
        ]
    )
    for row in report.campaign_reports:
        writer.writerow(
            [
                row.campaign_id,
                row.campaign_name,
                row.platform_name,
                row.status,
                _csv_num(row.total_budget),
                _csv_num(row.spend),
                _csv_num(row.remaining_budget),
                _csv_num(row.budget_utilization_pct),
                row.impressions,
                row.clicks,
                row.conversions,
                _csv_num(row.ctr_pct),
                _csv_num(row.cpc),
                _csv_num(row.cpa),
                _csv_num(row.conversion_rate_pct),
                _csv_num(row.revenue),
                _csv_num(row.roas),
                "available" if row.roas_available else "unavailable",
                "true" if row.includes_simulated_data else "false",
                range_label,
            ]
        )

    return buf.getvalue(), filename


def generate_platforms_csv(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> tuple[str, str]:
    """Generate Platform Performance CSV content and filename."""
    report = get_reports_summary(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
    range_label = _format_date_label(start_date, end_date)
    filename = f"adpilot_platform_performance_{range_label}.csv"

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "platform_id",
            "platform_code",
            "platform_name",
            "campaign_count",
            "total_budget",
            "total_spend",
            "remaining_budget",
            "budget_utilization_pct",
            "impressions",
            "clicks",
            "conversions",
            "ctr_pct",
            "cpc",
            "cpa",
            "revenue",
            "roas",
            "roas_status",
            "includes_simulated_data",
            "date_range",
        ]
    )
    for row in report.platform_reports:
        writer.writerow(
            [
                row.platform_id,
                row.platform_code,
                row.platform_name,
                row.campaign_count,
                _csv_num(row.total_budget),
                _csv_num(row.total_spend),
                _csv_num(row.remaining_budget),
                _csv_num(row.budget_utilization_pct),
                row.impressions,
                row.clicks,
                row.conversions,
                _csv_num(row.ctr_pct),
                _csv_num(row.cpc),
                _csv_num(row.cpa),
                _csv_num(row.revenue),
                _csv_num(row.roas),
                "available" if row.roas_available else "unavailable",
                "true" if report.includes_simulated_data else "false",
                range_label,
            ]
        )

    return buf.getvalue(), filename


def generate_spending_csv(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> tuple[str, str]:
    """Generate Spending Summary CSV content and filename."""
    report = get_reports_summary(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
        campaign_id=campaign_id,
    )
    range_label = _format_date_label(start_date, end_date)
    filename = f"adpilot_spending_summary_{range_label}.csv"

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "scope",
            "name",
            "platform",
            "status",
            "total_budget",
            "total_spend",
            "remaining_budget",
            "budget_utilization_pct",
            "date_range",
            "includes_simulated_data",
        ]
    )
    spending = report.spending_report
    writer.writerow(
        [
            "overall_total",
            "All Filtered Campaigns",
            "All",
            "all",
            _csv_num(spending.total_budget),
            _csv_num(spending.total_spend),
            _csv_num(spending.remaining_budget),
            _csv_num(spending.budget_utilization_pct),
            range_label,
            "true" if report.includes_simulated_data else "false",
        ]
    )
    for p in spending.by_platform:
        writer.writerow(
            [
                "platform",
                p.platform_name,
                p.platform_name,
                "active_or_mixed",
                _csv_num(p.total_budget),
                _csv_num(p.total_spend),
                _csv_num(p.remaining_budget),
                _csv_num(p.budget_utilization_pct),
                range_label,
                "true" if report.includes_simulated_data else "false",
            ]
        )
    for c in spending.by_campaign:
        writer.writerow(
            [
                "campaign",
                c.campaign_name,
                c.platform_name,
                c.status,
                _csv_num(c.total_budget),
                _csv_num(c.total_spend),
                _csv_num(c.remaining_budget),
                _csv_num(c.budget_utilization_pct),
                range_label,
                "true" if report.includes_simulated_data else "false",
            ]
        )

    return buf.getvalue(), filename
