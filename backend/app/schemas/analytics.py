"""Pydantic v2 response schemas for Advertising Analytics APIs."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class DateRangeMeta(BaseModel):
    """Effective date window applied to metric aggregations."""

    start_date: date | None = None
    end_date: date | None = None


class AnalyticsOverviewResponse(BaseModel):
    """Aggregate KPIs and calculated ratios across filtered campaigns."""

    total_campaigns: int
    active_campaigns: int
    total_budget: Decimal
    total_spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal
    total_impressions: int
    total_clicks: int
    total_conversions: int
    ctr_pct: Decimal
    cpc: Decimal | None = None
    cpa: Decimal | None = None
    conversion_rate_pct: Decimal
    revenue: Decimal
    roas: Decimal | None = None
    roas_available: bool
    roas_note: str | None = None
    includes_simulated_data: bool
    data_source_note: str
    date_range: DateRangeMeta


class DailyPerformancePoint(BaseModel):
    """Single day of aggregated advertising performance metrics."""

    recorded_date: date
    impressions: int
    clicks: int
    spend: Decimal
    conversions: int
    revenue: Decimal
    ctr_pct: Decimal
    cpc: Decimal | None = None
    cpa: Decimal | None = None
    conversion_rate_pct: Decimal
    roas: Decimal | None = None
    roas_available: bool
    includes_simulated_data: bool


class CampaignPerformanceResponse(BaseModel):
    """Time-series daily performance and totals for filtered campaigns."""

    series: list[DailyPerformancePoint]
    total_impressions: int
    total_clicks: int
    total_conversions: int
    total_spend: Decimal
    revenue: Decimal
    ctr_pct: Decimal
    cpc: Decimal | None = None
    cpa: Decimal | None = None
    conversion_rate_pct: Decimal
    roas: Decimal | None = None
    roas_available: bool
    roas_note: str | None = None
    includes_simulated_data: bool
    data_source_note: str
    date_range: DateRangeMeta


class CampaignComparisonItem(BaseModel):
    """Aggregated performance metrics for one campaign."""

    campaign_id: int
    campaign_name: str
    platform_id: int
    platform_code: str
    platform_name: str
    status: str
    objective: str
    total_budget: Decimal
    daily_budget: Decimal
    spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal
    impressions: int
    clicks: int
    conversions: int
    ctr_pct: Decimal
    cpc: Decimal | None = None
    cpa: Decimal | None = None
    conversion_rate_pct: Decimal
    revenue: Decimal
    roas: Decimal | None = None
    roas_available: bool
    roas_note: str | None = None
    includes_simulated_data: bool


class CampaignComparisonResponse(BaseModel):
    """Side-by-side comparison of campaigns matching filters."""

    campaigns: list[CampaignComparisonItem]
    includes_simulated_data: bool
    data_source_note: str
    date_range: DateRangeMeta


class PlatformBudgetSummary(BaseModel):
    """Budget allocation and spend summary for a single advertising platform."""

    platform_id: int
    platform_code: str
    platform_name: str
    campaign_count: int
    active_campaign_count: int
    total_budget: Decimal
    total_spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal


class StatusSummaryItem(BaseModel):
    """Campaign lifecycle count and share percentage."""

    status: str
    count: int
    share_pct: Decimal


class OverspendingCampaignItem(BaseModel):
    """Campaign approaching or exceeding its total budget."""

    campaign_id: int
    campaign_name: str
    platform_name: str
    total_budget: Decimal
    total_spend: Decimal
    budget_utilization_pct: Decimal


class BudgetSummaryResponse(BaseModel):
    """Overall budget utilization, platform breakdown, and overspending summary."""

    total_campaigns: int
    total_budget: Decimal
    total_spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal
    by_platform: list[PlatformBudgetSummary]
    by_status: list[StatusSummaryItem]
    overspending_campaigns: list[OverspendingCampaignItem]
    includes_simulated_data: bool
    data_source_note: str
    date_range: DateRangeMeta
