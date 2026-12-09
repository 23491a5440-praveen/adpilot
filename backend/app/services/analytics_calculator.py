"""Pure calculation helpers for advertising performance metrics.

All ratios handle division by zero safely and use quantized Decimal precision.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from app.utils.exceptions import DomainValidationError

TWO_DP = Decimal("0.01")
HUNDRED = Decimal("100")


def _round2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _require_non_negative_int(value: int, field_name: str) -> None:
    if value < 0:
        raise DomainValidationError(f"{field_name} cannot be negative.")


def _require_non_negative_decimal(value: Decimal, field_name: str) -> None:
    if value < Decimal("0"):
        raise DomainValidationError(f"{field_name} cannot be negative.")


def calculate_ctr(clicks: int, impressions: int) -> Decimal:
    """Click-Through Rate (%) = (Clicks / Impressions) * 100."""
    _require_non_negative_int(clicks, "clicks")
    _require_non_negative_int(impressions, "impressions")
    if impressions <= 0 or clicks <= 0:
        return Decimal("0.00")
    return _round2((Decimal(clicks) / Decimal(impressions)) * HUNDRED)


def calculate_cpc(spend: Decimal, clicks: int) -> Decimal | None:
    """Cost Per Click = Spend / Clicks. Returns None when clicks == 0."""
    _require_non_negative_decimal(spend, "spend")
    _require_non_negative_int(clicks, "clicks")
    if clicks <= 0:
        return None
    return _round2(spend / Decimal(clicks))


def calculate_cpa(spend: Decimal, conversions: int) -> Decimal | None:
    """Cost Per Acquisition = Spend / Conversions. Returns None when conversions == 0."""
    _require_non_negative_decimal(spend, "spend")
    _require_non_negative_int(conversions, "conversions")
    if conversions <= 0:
        return None
    return _round2(spend / Decimal(conversions))


def calculate_conversion_rate(conversions: int, clicks: int) -> Decimal:
    """Conversion Rate (%) = (Conversions / Clicks) * 100."""
    _require_non_negative_int(conversions, "conversions")
    _require_non_negative_int(clicks, "clicks")
    if clicks <= 0 or conversions <= 0:
        return Decimal("0.00")
    return _round2((Decimal(conversions) / Decimal(clicks)) * HUNDRED)


def calculate_budget_utilization(spend: Decimal, total_budget: Decimal) -> Decimal:
    """Budget Utilization (%) = (Spend / Total Budget) * 100."""
    _require_non_negative_decimal(spend, "spend")
    _require_non_negative_decimal(total_budget, "total_budget")
    if total_budget <= Decimal("0") or spend <= Decimal("0"):
        return Decimal("0.00")
    return _round2((spend / total_budget) * HUNDRED)


def calculate_roas(
    revenue: Decimal | None,
    spend: Decimal,
) -> tuple[Decimal | None, bool, str | None]:
    """Return on Ad Spend = Revenue / Spend.

    Never invents revenue when unavailable. Returns (roas, is_available, note).
    """
    _require_non_negative_decimal(spend, "spend")
    if revenue is not None:
        _require_non_negative_decimal(revenue, "revenue")
    if revenue is None or revenue <= Decimal("0"):
        return (
            None,
            False,
            "Revenue data is unavailable or zero; ROAS cannot be calculated.",
        )
    if spend <= Decimal("0"):
        return (
            None,
            False,
            "Total spend is zero; ROAS cannot be calculated.",
        )
    return _round2(revenue / spend), True, None


@dataclass(frozen=True)
class MetricTotals:
    """Calculated performance ratios for an aggregated metric slice."""

    impressions: int
    clicks: int
    conversions: int
    spend: Decimal
    revenue: Decimal
    ctr_pct: Decimal
    cpc: Decimal | None
    cpa: Decimal | None
    conversion_rate_pct: Decimal
    roas: Decimal | None
    roas_available: bool
    roas_note: str | None


def compute_metric_totals(
    *,
    impressions: int,
    clicks: int,
    conversions: int,
    spend: Decimal,
    revenue: Decimal | None,
) -> MetricTotals:
    """Compute all standard advertising performance metrics safely."""
    clean_spend = _round2(spend)
    clean_revenue = _round2(revenue) if revenue is not None else Decimal("0.00")
    roas, roas_available, roas_note = calculate_roas(revenue, clean_spend)

    return MetricTotals(
        impressions=impressions,
        clicks=clicks,
        conversions=conversions,
        spend=clean_spend,
        revenue=clean_revenue,
        ctr_pct=calculate_ctr(clicks, impressions),
        cpc=calculate_cpc(clean_spend, clicks),
        cpa=calculate_cpa(clean_spend, conversions),
        conversion_rate_pct=calculate_conversion_rate(conversions, clicks),
        roas=roas,
        roas_available=roas_available,
        roas_note=roas_note,
    )
