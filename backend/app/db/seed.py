"""Idempotent simulated database seeder for AdPilot.

Populates advertising platforms, 12 simulated campaigns across Google Ads,
Instagram, and YouTube, daily simulated performance metrics, and transparent
rule-based budget recommendations and campaign alerts.

Run from backend/:
    python -m app.db.seed
"""

from datetime import date, timedelta
from decimal import Decimal
import os
import secrets
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import ensure_database_exists, get_session_factory
from app.core.security import hash_password
from app.models import (
    AdvertisingPlatform,
    BudgetRecommendation,
    Campaign,
    CampaignAlert,
    CampaignPerformanceMetric,
    User,
)

PLATFORMS_DATA = [
    {
        "code": "google_ads",
        "name": "Google Ads",
        "description": "Search and Shopping campaign simulation.",
    },
    {
        "code": "instagram",
        "name": "Instagram",
        "description": "Social feed, Stories, and Reels campaign simulation.",
    },
    {
        "code": "youtube",
        "name": "YouTube",
        "description": "In-stream and Shorts video campaign simulation.",
    },
]

# Deterministic campaign templates so sample data is realistic and reproducible.
# Each profile defines how daily simulated metrics behave over 10 days.
CAMPAIGN_TEMPLATES = [
    {
        "name": "Q4 Search - High Intent SaaS Leads",
        "platform_code": "google_ads",
        "status": "active",
        "objective": "conversions",
        "total_budget": Decimal("5000.00"),
        "daily_budget": Decimal("250.00"),
        "start_offset_days": -20,
        "end_offset_days": 10,
        "metric_days": 10,
        "daily_impressions": 6200,
        "ctr": Decimal("0.045"),
        "daily_spend": Decimal("235.00"),
        "conv_rate": Decimal("0.075"),
        "avg_order_value": Decimal("320.00"),
    },
    {
        "name": "Google Shopping - Winter Apparel",
        "platform_code": "google_ads",
        "status": "active",
        "objective": "conversions",
        "total_budget": Decimal("3200.00"),
        "daily_budget": Decimal("220.00"),
        "start_offset_days": -15,
        "end_offset_days": 15,
        "metric_days": 10,
        "daily_impressions": 9400,
        "ctr": Decimal("0.022"),
        "daily_spend": Decimal("305.00"),  # Overspending daily budget & high total utilization
        "conv_rate": Decimal("0.028"),
        "avg_order_value": Decimal("85.00"),
    },
    {
        "name": "Brand Exact Match - Core Keywords",
        "platform_code": "google_ads",
        "status": "active",
        "objective": "traffic",
        "total_budget": Decimal("2000.00"),
        "daily_budget": Decimal("100.00"),
        "start_offset_days": -12,
        "end_offset_days": 18,
        "metric_days": 10,
        "daily_impressions": 4100,
        "ctr": Decimal("0.062"),
        "daily_spend": Decimal("82.00"),
        "conv_rate": Decimal("0.055"),
        "avg_order_value": Decimal("190.00"),
    },
    {
        "name": "Competitor Conquest - Display Retargeting",
        "platform_code": "google_ads",
        "status": "paused",
        "objective": "conversions",
        "total_budget": Decimal("1800.00"),
        "daily_budget": Decimal("120.00"),
        "start_offset_days": -25,
        "end_offset_days": 5,
        "metric_days": 10,
        "daily_impressions": 15000,
        "ctr": Decimal("0.006"),  # Low CTR
        "daily_spend": Decimal("115.00"),
        "conv_rate": Decimal("0.012"),  # High CPA
        "avg_order_value": Decimal("75.00"),
    },
    {
        "name": "Instagram Reels - New Product Launch",
        "platform_code": "instagram",
        "status": "active",
        "objective": "awareness",
        "total_budget": Decimal("4000.00"),
        "daily_budget": Decimal("200.00"),
        "start_offset_days": -14,
        "end_offset_days": 16,
        "metric_days": 10,
        "daily_impressions": 18500,
        "ctr": Decimal("0.026"),
        "daily_spend": Decimal("185.00"),
        "conv_rate": Decimal("0.032"),
        "avg_order_value": Decimal("145.00"),
    },
    {
        "name": "Instagram Stories - Flash Sale Promo",
        "platform_code": "instagram",
        "status": "active",
        "objective": "conversions",
        "total_budget": Decimal("2400.00"),
        "daily_budget": Decimal("180.00"),
        "start_offset_days": -11,
        "end_offset_days": 9,
        "metric_days": 10,
        "daily_impressions": 12200,
        "ctr": Decimal("0.019"),
        "daily_spend": Decimal("228.00"),  # Exceeds daily budget & 95% total spend
        "conv_rate": Decimal("0.025"),
        "avg_order_value": Decimal("90.00"),
    },
    {
        "name": "Instagram Carousel - Lookalike Audience",
        "platform_code": "instagram",
        "status": "completed",
        "objective": "conversions",
        "total_budget": Decimal("1500.00"),
        "daily_budget": Decimal("150.00"),
        "start_offset_days": -30,
        "end_offset_days": -1,
        "metric_days": 10,
        "daily_impressions": 8800,
        "ctr": Decimal("0.031"),
        "daily_spend": Decimal("146.00"),
        "conv_rate": Decimal("0.048"),
        "avg_order_value": Decimal("165.00"),
    },
    {
        "name": "Instagram Influencer Whitelist - Spring Preview",
        "platform_code": "instagram",
        "status": "draft",
        "objective": "awareness",
        "total_budget": Decimal("2800.00"),
        "daily_budget": Decimal("140.00"),
        "start_offset_days": 3,
        "end_offset_days": 23,
        "metric_days": 0,  # Draft campaign has no metrics yet
        "daily_impressions": 0,
        "ctr": Decimal("0"),
        "daily_spend": Decimal("0"),
        "conv_rate": Decimal("0"),
        "avg_order_value": Decimal("0"),
    },
    {
        "name": "YouTube In-Stream - Product Demo Funnel",
        "platform_code": "youtube",
        "status": "active",
        "objective": "conversions",
        "total_budget": Decimal("4500.00"),
        "daily_budget": Decimal("225.00"),
        "start_offset_days": -16,
        "end_offset_days": 14,
        "metric_days": 10,
        "daily_impressions": 14000,
        "ctr": Decimal("0.024"),
        "daily_spend": Decimal("210.00"),
        "conv_rate": Decimal("0.052"),
        "avg_order_value": Decimal("260.00"),
    },
    {
        "name": "YouTube Shorts - Creator Collab Awareness",
        "platform_code": "youtube",
        "status": "active",
        "objective": "awareness",
        "total_budget": Decimal("2200.00"),
        "daily_budget": Decimal("160.00"),
        "start_offset_days": -13,
        "end_offset_days": 12,
        "metric_days": 10,
        "daily_impressions": 22000,
        "ctr": Decimal("0.007"),  # Low CTR
        "daily_spend": Decimal("198.00"),  # Exceeds daily budget & 90% total spend
        "conv_rate": Decimal("0.015"),
        "avg_order_value": Decimal("70.00"),
    },
    {
        "name": "YouTube Remarketing - Cart Abandoners",
        "platform_code": "youtube",
        "status": "paused",
        "objective": "conversions",
        "total_budget": Decimal("1600.00"),
        "daily_budget": Decimal("110.00"),
        "start_offset_days": -22,
        "end_offset_days": 8,
        "metric_days": 10,
        "daily_impressions": 5400,
        "ctr": Decimal("0.015"),
        "daily_spend": Decimal("104.00"),
        "conv_rate": Decimal("0.018"),
        "avg_order_value": Decimal("80.00"),
    },
    {
        "name": "YouTube Discovery - Tutorial Series",
        "platform_code": "youtube",
        "status": "completed",
        "objective": "traffic",
        "total_budget": Decimal("1200.00"),
        "daily_budget": Decimal("120.00"),
        "start_offset_days": -28,
        "end_offset_days": -3,
        "metric_days": 10,
        "daily_impressions": 9200,
        "ctr": Decimal("0.028"),
        "daily_spend": Decimal("115.00"),
        "conv_rate": Decimal("0.042"),
        "avg_order_value": Decimal("150.00"),
    },
]


def _seed_platforms(db: Session) -> tuple[dict[str, AdvertisingPlatform], int]:
    inserted = 0
    platform_map: dict[str, AdvertisingPlatform] = {}

    for item in PLATFORMS_DATA:
        existing = db.scalar(
            select(AdvertisingPlatform).where(AdvertisingPlatform.code == item["code"])
        )
        if existing is None:
            existing = AdvertisingPlatform(**item)
            db.add(existing)
            db.flush()
            inserted += 1
        platform_map[item["code"]] = existing

    return platform_map, inserted


def _build_daily_metric(
    campaign_id: int,
    recorded_date: date,
    day_index: int,
    template: dict,
) -> CampaignPerformanceMetric:
    # Deterministic daily wave (0.90 to 1.10) so charts look realistic without randomness.
    factor = Decimal(str(0.90 + ((day_index % 5) * 0.05)))
    impressions = int(Decimal(template["daily_impressions"]) * factor)
    clicks = min(impressions, max(0, int(Decimal(impressions) * template["ctr"])))
    spend = (template["daily_spend"] * factor).quantize(Decimal("0.01"))
    conversions = max(0, int(Decimal(clicks) * template["conv_rate"]))
    simulated_revenue = (Decimal(conversions) * template["avg_order_value"]).quantize(
        Decimal("0.01")
    )

    return CampaignPerformanceMetric(
        campaign_id=campaign_id,
        recorded_date=recorded_date,
        impressions=impressions,
        clicks=clicks,
        spend=spend,
        conversions=conversions,
        simulated_revenue=simulated_revenue,
        is_simulated=True,
    )


def _evaluate_rule_based_signals(
    db: Session,
    campaign: Campaign,
    metrics: list[CampaignPerformanceMetric],
) -> tuple[int, int]:
    """Create deterministic, transparent recommendations & alerts for a campaign."""
    if not metrics or campaign.status == "draft":
        return 0, 0

    total_spend = sum((m.spend for m in metrics), Decimal("0.00"))
    total_impressions = sum(m.impressions for m in metrics)
    total_clicks = sum(m.clicks for m in metrics)
    total_conversions = sum(m.conversions for m in metrics)
    total_revenue = sum((m.simulated_revenue for m in metrics), Decimal("0.00"))
    avg_daily_spend = total_spend / Decimal(len(metrics))

    utilization_pct = (total_spend / campaign.total_budget) * Decimal("100")
    ctr_pct = (
        (Decimal(total_clicks) / Decimal(total_impressions)) * Decimal("100")
        if total_impressions > 0
        else Decimal("0")
    )
    cpa = (
        total_spend / Decimal(total_conversions)
        if total_conversions > 0
        else total_spend
    )
    roas = total_revenue / total_spend if total_spend > 0 else Decimal("0")

    rec_inserted = 0
    alert_inserted = 0

    def add_recommendation(rule_code: str, suggested_budget: Decimal, reason: str) -> None:
        nonlocal rec_inserted
        exists = db.scalar(
            select(BudgetRecommendation).where(
                BudgetRecommendation.campaign_id == campaign.id,
                BudgetRecommendation.rule_code == rule_code,
            )
        )
        if exists is None:
            db.add(
                BudgetRecommendation(
                    campaign_id=campaign.id,
                    current_budget=campaign.total_budget,
                    recommended_budget=suggested_budget.quantize(Decimal("0.01")),
                    recommendation_reason=reason,
                    rule_code=rule_code,
                    status="pending",
                )
            )
            rec_inserted += 1

    def add_alert(alert_type: str, severity: str, message: str) -> None:
        nonlocal alert_inserted
        exists = db.scalar(
            select(CampaignAlert).where(
                CampaignAlert.campaign_id == campaign.id,
                CampaignAlert.alert_type == alert_type,
            )
        )
        if exists is None:
            db.add(
                CampaignAlert(
                    campaign_id=campaign.id,
                    alert_type=alert_type,
                    severity=severity,
                    alert_message=message,
                    is_read=False,
                )
            )
            alert_inserted += 1

    # Rule 1: Overspending daily cap or >= 85% budget utilization
    if avg_daily_spend > campaign.daily_budget or utilization_pct >= Decimal("85"):
        severity = "critical" if utilization_pct >= Decimal("95") else "warning"
        add_alert(
            "overspend",
            severity,
            (
                f"Campaign '{campaign.name}' has spent ${total_spend:.2f} "
                f"({utilization_pct:.1f}% of ${campaign.total_budget:.2f} total budget) "
                f"with avg daily spend ${avg_daily_spend:.2f} vs ${campaign.daily_budget:.2f} cap."
            ),
        )
        if roas < Decimal("1.5"):
            add_recommendation(
                "REDUCE_OVERSPEND",
                campaign.total_budget * Decimal("0.80"),
                (
                    f"Budget utilization is {utilization_pct:.1f}% with low simulated ROAS "
                    f"({roas:.2f}x). Recommend reducing budget by 20%."
                ),
            )

    # Rule 2: Strong performer with high ROAS -> scale budget
    if campaign.status == "active" and roas >= Decimal("2.5") and cpa <= Decimal("40"):
        add_recommendation(
            "SCALE_HIGH_ROAS",
            campaign.total_budget * Decimal("1.20"),
            (
                f"Strong simulated ROAS ({roas:.2f}x) and low CPA (${cpa:.2f}). "
                "Recommend increasing total budget by 20% to capture more conversions."
            ),
        )

    # Rule 3: High CPA warning
    if cpa > Decimal("55"):
        add_alert(
            "high_cpa",
            "warning",
            f"Simulated CPA is ${cpa:.2f}, exceeding the $55.00 efficiency target.",
        )
        add_recommendation(
            "CUT_HIGH_CPA",
            campaign.total_budget * Decimal("0.75"),
            f"Simulated CPA is elevated (${cpa:.2f}). Recommend reducing budget by 25%.",
        )

    # Rule 4: Low CTR warning
    if total_impressions >= 1000 and ctr_pct < Decimal("1.0"):
        add_alert(
            "low_ctr",
            "info",
            f"Simulated CTR is {ctr_pct:.2f}%, below the 1.00% engagement benchmark.",
        )

    return rec_inserted, alert_inserted


DEMO_USER_EMAIL = "demo@adpilot.local"


def _seed_demo_user(
    db: Session,
    demo_password: str | None = None,
) -> tuple[User, int, str | None]:
    existing = db.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
    if existing is not None:
        return existing, 0, None

    raw_password = demo_password or os.environ.get("ADPILOT_DEMO_PASSWORD")
    generated = None
    if not raw_password:
        raw_password = secrets.token_urlsafe(12) + "9a"
        generated = raw_password

    user = User(
        full_name="AdPilot Demo Workspace",
        email=DEMO_USER_EMAIL,
        hashed_password=hash_password(raw_password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user, 1, generated


def seed_database(
    db: Session,
    reference_date: date | None = None,
    demo_password: str | None = None,
) -> dict[str, int]:
    """Insert demo user, platforms, campaigns, simulated metrics, recommendations, and alerts.

    Safe to call multiple times: existing records are preserved and never duplicated.
    """
    base_date = reference_date or date.today()
    demo_user, user_count, generated_pw = _seed_demo_user(db, demo_password=demo_password)
    platform_map, platform_count = _seed_platforms(db)

    campaign_count = 0
    metric_count = 0
    recommendation_count = 0
    alert_count = 0

    for template in CAMPAIGN_TEMPLATES:
        platform = platform_map[template["platform_code"]]
        campaign = db.scalar(
            select(Campaign).where(
                Campaign.name == template["name"],
                Campaign.platform_id == platform.id,
                Campaign.user_id == demo_user.id,
            )
        )
        if campaign is None:
            campaign = Campaign(
                user_id=demo_user.id,
                platform_id=platform.id,
                name=template["name"],
                status=template["status"],
                objective=template["objective"],
                total_budget=template["total_budget"],
                daily_budget=template["daily_budget"],
                start_date=base_date + timedelta(days=template["start_offset_days"]),
                end_date=base_date + timedelta(days=template["end_offset_days"]),
            )
            db.add(campaign)
            db.flush()
            campaign_count += 1

        existing_metrics = list(
            db.scalars(
                select(CampaignPerformanceMetric).where(
                    CampaignPerformanceMetric.campaign_id == campaign.id
                )
            ).all()
        )
        if existing_metrics and reference_date is None:
            campaign_metrics = existing_metrics
        else:
            campaign_metrics = []
            days = template["metric_days"]
            for i in range(days):
                metric_date = base_date - timedelta(days=days - i)
                metric = db.scalar(
                    select(CampaignPerformanceMetric).where(
                        CampaignPerformanceMetric.campaign_id == campaign.id,
                        CampaignPerformanceMetric.recorded_date == metric_date,
                    )
                )
                if metric is None:
                    metric = _build_daily_metric(campaign.id, metric_date, i, template)
                    db.add(metric)
                    metric_count += 1
                campaign_metrics.append(metric)

        db.flush()
        rec_added, alert_added = _evaluate_rule_based_signals(
            db, campaign, campaign_metrics
        )
        recommendation_count += rec_added
        alert_count += alert_added

    db.commit()
    summary = {
        "users": user_count,
        "platforms": platform_count,
        "campaigns": campaign_count,
        "metrics": metric_count,
        "recommendations": recommendation_count,
        "alerts": alert_count,
    }
    if generated_pw and __name__ == "__main__":
        print(f"Created simulated demo account: email={DEMO_USER_EMAIL} password={generated_pw}")
    return summary


def main() -> int:
    """CLI entry point for seeding the configured database."""
    ensure_database_exists()
    session_factory = get_session_factory()
    with session_factory() as db:
        summary = seed_database(db)
    print("AdPilot database seed completed (newly inserted records):", summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
