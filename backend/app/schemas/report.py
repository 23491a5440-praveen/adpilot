"""Pydantic v2 schemas for Advertising Reports."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.analytics import CampaignComparisonItem, DateRangeMeta


class PlatformReportItem(BaseModel):
    """Cross-platform aggregated performance metrics."""

    platform_id: int
    platform_code: str
    platform_name: str
    campaign_count: int
    active_campaign_count: int
    total_budget: Decimal
    total_spend: Decimal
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


class DailySpendingPoint(BaseModel):
    """Single day of spending and traffic activity."""

    recorded_date: date
    spend: Decimal
    impressions: int
    clicks: int
    conversions: int


class CampaignSpendingItem(BaseModel):
    """Spending breakdown for one campaign."""

    campaign_id: int
    campaign_name: str
    platform_name: str
    status: str
    total_budget: Decimal
    total_spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal


class PlatformSpendingItem(BaseModel):
    """Spending breakdown for one platform."""

    platform_id: int
    platform_code: str
    platform_name: str
    total_budget: Decimal
    total_spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal


class SpendingReportSummary(BaseModel):
    """Spending totals, platform/campaign breakdowns, and daily trend."""

    total_budget: Decimal
    total_spend: Decimal
    remaining_budget: Decimal
    budget_utilization_pct: Decimal
    by_platform: list[PlatformSpendingItem]
    by_campaign: list[CampaignSpendingItem]
    daily_trend: list[DailySpendingPoint]


class ReportsSummaryResponse(BaseModel):
    """Unified payload for Campaign, Platform, and Spending reports."""

    campaign_reports: list[CampaignComparisonItem]
    platform_reports: list[PlatformReportItem]
    spending_report: SpendingReportSummary
    includes_simulated_data: bool
    data_source_note: str
    date_range: DateRangeMeta
