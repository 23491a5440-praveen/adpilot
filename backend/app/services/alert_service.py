"""Rule-based Smart Alert evaluation and management service."""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import CampaignAlert
from app.repositories import alert_repository, analytics_repository
from app.schemas.alert import AlertEvaluationResponse, AlertItem, AlertListResponse
from app.services import settings_service
from app.services.analytics_calculator import (
    calculate_budget_utilization,
    compute_metric_totals,
)
from app.utils.exceptions import ResourceNotFoundError

HIGH_SPEND_THRESHOLD = Decimal("200.00")
LOW_CONV_RATE_THRESHOLD = Decimal("1.00")
LOW_CTR_THRESHOLD = Decimal("1.00")
HIGH_CPA_THRESHOLD = Decimal("55.00")
ENDING_SOON_DAYS = 5

ALERT_TITLES = {
    "budget_exhausted": "Budget Exhausted (100%+)",
    "overspend": "Budget Approaching Limit (85%+)",
    "high_spend_low_conversions": "High Spend with Low Conversions",
    "low_ctr": "Low Click-Through Rate (CTR)",
    "high_cpa": "High Cost Per Acquisition (CPA)",
    "ending_soon": "Campaign Approaching End Date",
    "no_performance_data": "No Recorded Performance Data",
}


def _title_for_alert_type(alert_type: str) -> str:
    return ALERT_TITLES.get(
        alert_type,
        alert_type.replace("_", " ").title(),
    )


def _to_alert_item(alert: CampaignAlert) -> AlertItem:
    return AlertItem(
        id=alert.id,
        campaign_id=alert.campaign_id,
        campaign_name=alert.campaign.name if alert.campaign else f"Campaign #{alert.campaign_id}",
        platform_id=alert.campaign.platform_id if alert.campaign else 0,
        platform_name=(
            alert.campaign.platform.name
            if alert.campaign and alert.campaign.platform
            else "Unknown"
        ),
        alert_type=alert.alert_type,
        title=_title_for_alert_type(alert.alert_type),
        description=alert.alert_message,
        severity=alert.severity,
        is_read=alert.is_read,
        created_at=alert.created_at,
    )


def evaluate_and_store_alerts(
    db: Session,
    *,
    user_id: int | None = None,
    reference_date: date | None = None,
) -> int:
    """Detect all 7 alert rules across owned campaigns without creating duplicates.

    Returns the count of newly inserted alerts.
    """
    today = reference_date or date.today()
    thresholds = settings_service.get_settings_data(user_id=user_id).thresholds
    campaign_rows = analytics_repository.get_campaign_aggregates(db, user_id=user_id)
    existing_keys = alert_repository.get_existing_alert_keys(db, user_id=user_id)

    new_alerts: list[CampaignAlert] = []

    def queue_alert(
        campaign_id: int,
        alert_type: str,
        severity: str,
        message: str,
    ) -> None:
        key = (campaign_id, alert_type)
        if key in existing_keys:
            return
        existing_keys.add(key)
        new_alerts.append(
            CampaignAlert(
                campaign_id=campaign_id,
                alert_type=alert_type,
                severity=severity,
                alert_message=message,
                is_read=False,
            )
        )

    for row in campaign_rows:
        cid = int(row["campaign_id"])
        cname = row["campaign_name"]
        status = row["status"]
        total_budget = Decimal(row["total_budget"])
        metric_rows = int(row["metric_rows"])
        end_date_val: date = row["end_date"]

        totals = compute_metric_totals(
            impressions=int(row["impressions"]),
            clicks=int(row["clicks"]),
            conversions=int(row["conversions"]),
            spend=Decimal(row["spend"]),
            revenue=Decimal(row["revenue"]) if metric_rows > 0 else None,
        )
        utilization_pct = calculate_budget_utilization(totals.spend, total_budget)

        # Rule 7: Campaign with no recorded performance data
        if status in ("active", "paused") and metric_rows == 0:
            queue_alert(
                cid,
                "no_performance_data",
                "info",
                f"Campaign '{cname}' is '{status}' but has no recorded performance metrics yet.",
            )

        # Rule 6: Campaign approaching its end date (within 5 days)
        days_remaining = (end_date_val - today).days
        if status == "active" and 0 <= days_remaining <= ENDING_SOON_DAYS:
            sev = "warning" if days_remaining <= 2 else "info"
            day_label = "today" if days_remaining == 0 else f"in {days_remaining} day(s)"
            queue_alert(
                cid,
                "ending_soon",
                sev,
                f"Active campaign '{cname}' ends {day_label} ({end_date_val.isoformat()}).",
            )

        if metric_rows == 0:
            continue

        # Rule 1 & 2: Budget utilization >= critical or >= warning
        if utilization_pct >= thresholds.budget_critical_pct:
            queue_alert(
                cid,
                "budget_exhausted",
                "critical",
                (
                    f"Campaign '{cname}' has spent {totals.spend:.2f} "
                    f"({utilization_pct:.1f}% of {total_budget:.2f} total budget), reaching or exceeding {thresholds.budget_critical_pct:.0f}%."
                ),
            )
        elif utilization_pct >= thresholds.budget_warning_pct:
            queue_alert(
                cid,
                "overspend",
                "warning",
                (
                    f"Campaign '{cname}' has spent {totals.spend:.2f} "
                    f"({utilization_pct:.1f}% of {total_budget:.2f} total budget), exceeding the {thresholds.budget_warning_pct:.0f}% threshold."
                ),
            )

        # Rule 3: High spend with low conversions
        if totals.spend >= thresholds.high_spend_threshold and (
            totals.conversions == 0
            or totals.conversion_rate_pct < LOW_CONV_RATE_THRESHOLD
        ):
            queue_alert(
                cid,
                "high_spend_low_conversions",
                "warning",
                (
                    f"Campaign '{cname}' spent {totals.spend:.2f} with {totals.conversions} "
                    f"conversion(s) ({totals.conversion_rate_pct:.2f}% conversion rate)."
                ),
            )

        # Rule 4: Low CTR
        if totals.impressions >= 1000 and totals.ctr_pct < thresholds.low_ctr_threshold:
            queue_alert(
                cid,
                "low_ctr",
                "info",
                (
                    f"Campaign '{cname}' CTR is {totals.ctr_pct:.2f}% across "
                    f"{totals.impressions:,} impressions (below {thresholds.low_ctr_threshold:.2f}% benchmark)."
                ),
            )

        # Rule 5: High CPA
        if totals.conversions > 0 and totals.cpa is not None and totals.cpa > thresholds.high_cpa_threshold:
            queue_alert(
                cid,
                "high_cpa",
                "warning",
                (
                    f"Campaign '{cname}' CPA is {totals.cpa:.2f}, exceeding the "
                    f"{thresholds.high_cpa_threshold:.2f} target."
                ),
            )

    return alert_repository.create_alerts_bulk(db, new_alerts)


def get_alerts(
    db: Session,
    *,
    user_id: int | None = None,
    severity: str | None = None,
    campaign_id: int | None = None,
    is_read: bool | None = None,
    evaluate: bool = True,
    reference_date: date | None = None,
) -> AlertListResponse:
    """Optionally evaluate new alerts (idempotently) and return filtered alerts."""
    if evaluate:
        evaluate_and_store_alerts(db, user_id=user_id, reference_date=reference_date)

    alerts = alert_repository.list_alerts(
        db,
        user_id=user_id,
        severity=severity,
        campaign_id=campaign_id,
        is_read=is_read,
    )
    if severity is None and campaign_id is None and is_read is None:
        unread_count = sum(1 for a in alerts if not a.is_read)
    else:
        unread_count = alert_repository.count_unread_alerts(db, user_id=user_id)

    campaign_rows = analytics_repository.get_campaign_aggregates(db, user_id=user_id)
    includes_simulated = any(bool(r["has_simulated"]) for r in campaign_rows)
    note = (
        "Alerts are evaluated from simulated advertising performance metrics (is_simulated=true)."
        if includes_simulated
        else "Alerts are evaluated from recorded campaign and performance data."
    )

    return AlertListResponse(
        alerts=[_to_alert_item(a) for a in alerts],
        total=len(alerts),
        unread_count=unread_count,
        includes_simulated_data=includes_simulated,
        data_source_note=note,
    )


def evaluate_alerts_endpoint(
    db: Session,
    *,
    user_id: int | None = None,
    reference_date: date | None = None,
) -> AlertEvaluationResponse:
    """Explicitly run alert detection and return creation summary."""
    created_count = evaluate_and_store_alerts(
        db, user_id=user_id, reference_date=reference_date
    )
    alerts = alert_repository.list_alerts(db, user_id=user_id)
    return AlertEvaluationResponse(
        created_count=created_count,
        total_alerts=len(alerts),
        alerts=[_to_alert_item(a) for a in alerts],
    )


def mark_alert_read(
    db: Session,
    alert_id: int,
    *,
    user_id: int | None = None,
    is_read: bool = True,
) -> AlertItem:
    """Update read status of an owned alert or raise ResourceNotFoundError."""
    alert = alert_repository.get_alert_by_id(db, alert_id, user_id=user_id)
    if alert is None:
        raise ResourceNotFoundError(f"Alert with ID {alert_id} was not found.")
    alert.is_read = is_read
    updated = alert_repository.save_alert(db, alert, user_id=user_id)
    return _to_alert_item(updated)
