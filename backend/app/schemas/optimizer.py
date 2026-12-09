"""Pydantic v2 schemas for the rule-based Smart Budget Optimizer."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.schemas.analytics import DateRangeMeta

OptimizerAction = Literal["increase", "decrease", "maintain", "insufficient_data"]
OptimizerCategory = Literal[
    "strong_performer",
    "poor_performance",
    "spending_too_quickly",
    "steady",
    "insufficient_data",
    "inactive",
]


class OptimizerRecommendationItem(BaseModel):
    """Explainable rule-based budget recommendation for a single campaign."""

    campaign_id: int
    campaign_name: str
    platform_id: int
    platform_code: str
    platform_name: str
    campaign_status: str
    performance_score: int | None = None
    category: OptimizerCategory
    action: OptimizerAction
    current_budget: Decimal
    suggested_budget: Decimal
    budget_difference: Decimal
    current_allocation_pct: Decimal
    expected_allocation_pct: Decimal
    explanation: str
    ctr_pct: Decimal
    cpc: Decimal | None = None
    cpa: Decimal | None = None
    conversion_rate_pct: Decimal
    roas: Decimal | None = None
    roas_available: bool
    budget_utilization_pct: Decimal
    remaining_budget: Decimal
    has_sufficient_data: bool
    includes_simulated_data: bool


class OptimizerAllocationSummary(BaseModel):
    """Aggregate budget allocation summary enforcing total budget safety cap."""

    total_campaigns: int
    total_current_budget: Decimal
    total_suggested_budget: Decimal
    net_budget_difference: Decimal
    reallocation_pool: Decimal
    within_total_budget_cap: bool
    campaigns_to_increase: int
    campaigns_to_decrease: int
    campaigns_to_maintain: int
    campaigns_insufficient_data: int
    includes_simulated_data: bool
    data_source_note: str
    safety_notice: str
    date_range: DateRangeMeta


class OptimizerRecommendationsResponse(BaseModel):
    """List of explainable recommendations plus allocation summary."""

    recommendations: list[OptimizerRecommendationItem]
    allocation_summary: OptimizerAllocationSummary
