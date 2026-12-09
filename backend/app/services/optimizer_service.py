"""Transparent rule-based Smart Budget Optimizer service.

Safety guarantees:
1. Recommendations only — never updates Campaign rows or budgets automatically.
2. Total suggested budget never exceeds total current budget.
3. Never invents ROAS when revenue is unavailable.
"""

from datetime import date
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.repositories import analytics_repository
from app.schemas.analytics import DateRangeMeta
from app.schemas.optimizer import (
    OptimizerAllocationSummary,
    OptimizerRecommendationItem,
    OptimizerRecommendationsResponse,
)
from app.services.analytics_calculator import (
    TWO_DP,
    calculate_budget_utilization,
    compute_metric_totals,
)
from app.utils.exceptions import DomainValidationError, ResourceNotFoundError

HUNDRED = Decimal("100")
INCREASE_RATE = Decimal("0.20")
OVERSPEND_REDUCE_RATE = Decimal("0.20")
POOR_REDUCE_RATE = Decimal("0.25")
SAFETY_NOTICE = (
    "Recommendations only based on available recorded metrics. "
    "AdPilot never modifies campaign budgets automatically, and results are not guaranteed."
)


def calculate_performance_score(
    *,
    ctr_pct: Decimal,
    conversion_rate_pct: Decimal,
    cpc: Decimal | None,
    cpa: Decimal | None,
    conversions: int,
    spend: Decimal,
    roas: Decimal | None,
    roas_available: bool,
    utilization_pct: Decimal,
    remaining_budget: Decimal,
    status: str,
) -> tuple[int, list[str]]:
    """Compute an explainable 0-100 performance score and factor breakdown."""
    reasons: list[str] = []

    # 1. Engagement (CTR: 0-25 pts)
    if ctr_pct >= Decimal("3.00"):
        ctr_pts = 25
    elif ctr_pct >= Decimal("1.50"):
        ctr_pts = 18
    elif ctr_pct >= Decimal("0.80"):
        ctr_pts = 10
    else:
        ctr_pts = 4
    reasons.append(f"CTR {ctr_pct:.2f}% ({ctr_pts}/25 pts)")

    # 2. Conversion Efficiency (Conv Rate 0-20 pts + CPA 0-15 pts = 35 pts)
    if conversion_rate_pct >= Decimal("5.00"):
        conv_pts = 20
    elif conversion_rate_pct >= Decimal("2.50"):
        conv_pts = 14
    elif conversion_rate_pct >= Decimal("1.00"):
        conv_pts = 8
    else:
        conv_pts = 2

    if conversions > 0 and cpa is not None:
        if cpa <= Decimal("25.00"):
            cpa_pts = 15
        elif cpa <= Decimal("55.00"):
            cpa_pts = 10
        else:
            cpa_pts = 3
        reasons.append(f"Conv. rate {conversion_rate_pct:.2f}% & CPA ${cpa:.2f} ({conv_pts + cpa_pts}/35 pts)")
    elif spend > Decimal("0.00"):
        cpa_pts = 0
        reasons.append(f"0 conversions on ${spend:.2f} spend ({conv_pts}/35 pts)")
    else:
        cpa_pts = 5
        reasons.append(f"No spend recorded ({conv_pts + cpa_pts}/35 pts)")

    # 3. Return / Cost Efficiency (0-25 pts)
    if roas_available and roas is not None:
        if roas >= Decimal("3.00"):
            return_pts = 25
        elif roas >= Decimal("2.00"):
            return_pts = 18
        elif roas >= Decimal("1.20"):
            return_pts = 10
        else:
            return_pts = 3
        reasons.append(f"ROAS {roas:.2f}x ({return_pts}/25 pts)")
    else:
        if cpc is not None:
            if cpc <= Decimal("1.20"):
                return_pts = 18
            elif cpc <= Decimal("2.50"):
                return_pts = 12
            else:
                return_pts = 5
            reasons.append(f"ROAS unavailable; CPC ${cpc:.2f} ({return_pts}/25 pts)")
        else:
            return_pts = 8
            reasons.append("ROAS & CPC unavailable (8/25 pts)")

    # 4. Budget Pacing & Headroom (0-15 pts)
    if status == "active" and utilization_pct < Decimal("85.00") and remaining_budget > Decimal("0.00"):
        pacing_pts = 15
    elif utilization_pct < Decimal("100.00") and remaining_budget > Decimal("0.00"):
        pacing_pts = 8
    else:
        pacing_pts = 2
    reasons.append(f"Budget utilization {utilization_pct:.1f}% ({pacing_pts}/15 pts)")

    total_score = ctr_pts + conv_pts + cpa_pts + return_pts + pacing_pts
    return total_score, reasons


def _validate_date_range(start_date: date | None, end_date: date | None) -> DateRangeMeta:
    if start_date is not None and end_date is not None and end_date < start_date:
        raise DomainValidationError("end_date must not be earlier than start_date.")
    return DateRangeMeta(start_date=start_date, end_date=end_date)


def _compute_optimizer_plan(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
) -> tuple[list[OptimizerRecommendationItem], OptimizerAllocationSummary]:
    date_range = _validate_date_range(start_date, end_date)
    rows = analytics_repository.get_campaign_aggregates(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
    )

    total_current_budget = sum(
        (Decimal(r["total_budget"]) for r in rows), Decimal("0.00")
    ).quantize(TWO_DP)
    has_metric_rows = any(int(r["metric_rows"]) > 0 for r in rows)
    includes_simulated = any(bool(r["has_simulated"]) for r in rows)

    drafts: list[dict] = []
    freed_pool = Decimal("0.00")
    total_desired_increase = Decimal("0.00")

    for row in rows:
        current_budget = Decimal(row["total_budget"]).quantize(TWO_DP)
        metric_rows = int(row["metric_rows"])
        totals = compute_metric_totals(
            impressions=int(row["impressions"]),
            clicks=int(row["clicks"]),
            conversions=int(row["conversions"]),
            spend=Decimal(row["spend"]),
            revenue=Decimal(row["revenue"]) if metric_rows > 0 else None,
        )
        remaining_budget = (current_budget - totals.spend).quantize(TWO_DP)
        utilization_pct = calculate_budget_utilization(totals.spend, current_budget)
        has_sufficient_data = metric_rows > 0 and totals.impressions > 0

        if not has_sufficient_data:
            drafts.append(
                {
                    "row": row,
                    "totals": totals,
                    "current_budget": current_budget,
                    "remaining_budget": remaining_budget,
                    "utilization_pct": utilization_pct,
                    "has_sufficient_data": False,
                    "score": None,
                    "category": "insufficient_data",
                    "action": "insufficient_data",
                    "suggested_budget": current_budget,
                    "desired_increase": Decimal("0.00"),
                    "explanation": (
                        "Insufficient recorded performance data in the selected window; "
                        "keeping current budget unchanged."
                    ),
                }
            )
            continue

        score, factor_notes = calculate_performance_score(
            ctr_pct=totals.ctr_pct,
            conversion_rate_pct=totals.conversion_rate_pct,
            cpc=totals.cpc,
            cpa=totals.cpa,
            conversions=totals.conversions,
            spend=totals.spend,
            roas=totals.roas,
            roas_available=totals.roas_available,
            utilization_pct=utilization_pct,
            remaining_budget=remaining_budget,
            status=row["status"],
        )
        score_summary = f"Performance score {score}/100 ({'; '.join(factor_notes)})."

        if row["status"] in ("completed", "draft"):
            drafts.append(
                {
                    "row": row,
                    "totals": totals,
                    "current_budget": current_budget,
                    "remaining_budget": remaining_budget,
                    "utilization_pct": utilization_pct,
                    "has_sufficient_data": True,
                    "score": score,
                    "category": "inactive",
                    "action": "maintain",
                    "suggested_budget": current_budget,
                    "desired_increase": Decimal("0.00"),
                    "explanation": (
                        f"Campaign status is '{row['status']}', so no budget reallocation "
                        f"is proposed. {score_summary}"
                    ),
                }
            )
            continue

        # Rule A: Spending too quickly with weak return/efficiency
        if utilization_pct >= Decimal("90.00") and (
            score < 60 or (totals.roas_available and totals.roas < Decimal("1.50"))
        ):
            reduction = (current_budget * OVERSPEND_REDUCE_RATE).quantize(
                TWO_DP, rounding=ROUND_HALF_UP
            )
            suggested = (current_budget - reduction).quantize(TWO_DP)
            freed_pool += reduction
            drafts.append(
                {
                    "row": row,
                    "totals": totals,
                    "current_budget": current_budget,
                    "remaining_budget": remaining_budget,
                    "utilization_pct": utilization_pct,
                    "has_sufficient_data": True,
                    "score": score,
                    "category": "spending_too_quickly",
                    "action": "decrease",
                    "suggested_budget": suggested,
                    "desired_increase": Decimal("0.00"),
                    "explanation": (
                        f"Spending quickly ({utilization_pct:.1f}% budget utilized) without "
                        f"strong return. Recommend trimming by 20% (${reduction:.2f}) to "
                        f"reallocate toward higher-scoring campaigns. {score_summary}"
                    ),
                }
            )
        # Rule B: Poor performance
        elif score < 45:
            reduction = (current_budget * POOR_REDUCE_RATE).quantize(
                TWO_DP, rounding=ROUND_HALF_UP
            )
            suggested = (current_budget - reduction).quantize(TWO_DP)
            freed_pool += reduction
            drafts.append(
                {
                    "row": row,
                    "totals": totals,
                    "current_budget": current_budget,
                    "remaining_budget": remaining_budget,
                    "utilization_pct": utilization_pct,
                    "has_sufficient_data": True,
                    "score": score,
                    "category": "poor_performance",
                    "action": "decrease",
                    "suggested_budget": suggested,
                    "desired_increase": Decimal("0.00"),
                    "explanation": (
                        f"Underperforming relative to efficiency benchmarks; recommend "
                        f"reducing budget by 25% (${reduction:.2f}). {score_summary}"
                    ),
                }
            )
        # Rule C: Strong performer candidate for reallocation increase
        elif (
            row["status"] == "active"
            and score >= 70
            and remaining_budget > Decimal("0.00")
        ):
            desired_inc = (current_budget * INCREASE_RATE).quantize(
                TWO_DP, rounding=ROUND_HALF_UP
            )
            total_desired_increase += desired_inc
            drafts.append(
                {
                    "row": row,
                    "totals": totals,
                    "current_budget": current_budget,
                    "remaining_budget": remaining_budget,
                    "utilization_pct": utilization_pct,
                    "has_sufficient_data": True,
                    "score": score,
                    "category": "strong_performer",
                    "action": "increase",
                    "suggested_budget": current_budget,  # Adjusted below using freed_pool
                    "desired_increase": desired_inc,
                    "factor_summary": score_summary,
                    "explanation": "",
                }
            )
        # Rule D: Steady performer -> maintain
        else:
            drafts.append(
                {
                    "row": row,
                    "totals": totals,
                    "current_budget": current_budget,
                    "remaining_budget": remaining_budget,
                    "utilization_pct": utilization_pct,
                    "has_sufficient_data": True,
                    "score": score,
                    "category": "steady",
                    "action": "maintain",
                    "suggested_budget": current_budget,
                    "desired_increase": Decimal("0.00"),
                    "explanation": (
                        f"Balanced performance; maintain current budget allocation. {score_summary}"
                    ),
                }
            )

    # Distribute freed_pool to strong_performer candidates without ever exceeding total_current_budget
    if total_desired_increase > Decimal("0.00"):
        scale = min(Decimal("1.00"), freed_pool / total_desired_increase)
        remaining_pool = freed_pool
        for d in drafts:
            if d["category"] != "strong_performer":
                continue
            if freed_pool <= Decimal("0.00"):
                d["action"] = "maintain"
                d["suggested_budget"] = d["current_budget"]
                d["explanation"] = (
                    f"Strong performer, but no excess budget is available from underperforming "
                    f"campaigns without exceeding the overall budget cap. {d['factor_summary']}"
                )
            else:
                raw_grant = (d["desired_increase"] * scale).quantize(
                    TWO_DP, rounding=ROUND_DOWN
                )
                grant = min(raw_grant, remaining_pool)
                remaining_pool -= grant
                if grant > Decimal("0.00"):
                    d["suggested_budget"] = (d["current_budget"] + grant).quantize(TWO_DP)
                    d["explanation"] = (
                        f"Strong performer eligible for +${grant:.2f} reallocated from "
                        f"underperforming/overspending campaigns (within total budget cap). "
                        f"{d['factor_summary']}"
                    )
                else:
                    d["action"] = "maintain"
                    d["suggested_budget"] = d["current_budget"]
                    d["explanation"] = (
                        f"Strong performer, but available reallocation pool was exhausted. "
                        f"{d['factor_summary']}"
                    )

    recommendations: list[OptimizerRecommendationItem] = []
    total_suggested_budget = Decimal("0.00")
    inc_count = dec_count = maint_count = insuff_count = 0

    for d in drafts:
        row = d["row"]
        totals = d["totals"]
        current_b = d["current_budget"]
        suggested_b = d["suggested_budget"]
        total_suggested_budget += suggested_b
        diff = (suggested_b - current_b).quantize(TWO_DP)

        current_alloc = (
            (current_b / total_current_budget * HUNDRED).quantize(TWO_DP, rounding=ROUND_HALF_UP)
            if total_current_budget > Decimal("0")
            else Decimal("0.00")
        )
        expected_alloc = (
            (suggested_b / total_current_budget * HUNDRED).quantize(TWO_DP, rounding=ROUND_HALF_UP)
            if total_current_budget > Decimal("0")
            else Decimal("0.00")
        )

        if d["action"] == "increase":
            inc_count += 1
        elif d["action"] == "decrease":
            dec_count += 1
        elif d["action"] == "insufficient_data":
            insuff_count += 1
        else:
            maint_count += 1

        recommendations.append(
            OptimizerRecommendationItem(
                campaign_id=row["campaign_id"],
                campaign_name=row["campaign_name"],
                platform_id=row["platform_id"],
                platform_code=row["platform_code"],
                platform_name=row["platform_name"],
                campaign_status=row["status"],
                performance_score=d["score"],
                category=d["category"],
                action=d["action"],
                current_budget=current_b,
                suggested_budget=suggested_b,
                budget_difference=diff,
                current_allocation_pct=current_alloc,
                expected_allocation_pct=expected_alloc,
                explanation=d["explanation"],
                ctr_pct=totals.ctr_pct,
                cpc=totals.cpc,
                cpa=totals.cpa,
                conversion_rate_pct=totals.conversion_rate_pct,
                roas=totals.roas,
                roas_available=totals.roas_available,
                budget_utilization_pct=d["utilization_pct"],
                remaining_budget=d["remaining_budget"],
                has_sufficient_data=d["has_sufficient_data"],
                includes_simulated_data=bool(row["has_simulated"]),
            )
        )

    recommendations.sort(
        key=lambda item: (
            -(item.performance_score if item.performance_score is not None else -1),
            item.campaign_id,
        )
    )

    net_diff = (total_suggested_budget - total_current_budget).quantize(TWO_DP)
    note = (
        "No performance metric records matched the selected filters."
        if not has_metric_rows
        else (
            "Recommendations computed using simulated advertising metrics (is_simulated=true)."
            if includes_simulated
            else "Recommendations computed using recorded campaign performance metrics."
        )
    )

    summary = OptimizerAllocationSummary(
        total_campaigns=len(recommendations),
        total_current_budget=total_current_budget,
        total_suggested_budget=total_suggested_budget.quantize(TWO_DP),
        net_budget_difference=net_diff,
        reallocation_pool=freed_pool.quantize(TWO_DP),
        within_total_budget_cap=total_suggested_budget <= total_current_budget,
        campaigns_to_increase=inc_count,
        campaigns_to_decrease=dec_count,
        campaigns_to_maintain=maint_count,
        campaigns_insufficient_data=insuff_count,
        includes_simulated_data=includes_simulated,
        data_source_note=note,
        safety_notice=SAFETY_NOTICE,
        date_range=date_range,
    )
    return recommendations, summary


def get_recommendations(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
    campaign_id: int | None = None,
) -> OptimizerRecommendationsResponse:
    """Return rule-based recommendations and total allocation summary."""
    recommendations, summary = _compute_optimizer_plan(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
    )
    if campaign_id is not None:
        recommendations = [r for r in recommendations if r.campaign_id == campaign_id]
    return OptimizerRecommendationsResponse(
        recommendations=recommendations,
        allocation_summary=summary,
    )


def get_allocation_summary(
    db: Session,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    platform_id: int | None = None,
    platform: str | None = None,
) -> OptimizerAllocationSummary:
    """Return overall budget allocation summary across filtered campaigns."""
    _, summary = _compute_optimizer_plan(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        platform_id=platform_id,
        platform=platform,
    )
    return summary


def get_campaign_recommendation(
    db: Session,
    campaign_id: int,
    *,
    user_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> OptimizerRecommendationItem:
    """Return recommendation for a single owned campaign or raise ResourceNotFoundError."""
    recommendations, _ = _compute_optimizer_plan(
        db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
    )
    for rec in recommendations:
        if rec.campaign_id == campaign_id:
            return rec
    raise ResourceNotFoundError(f"Campaign with ID {campaign_id} was not found.")
