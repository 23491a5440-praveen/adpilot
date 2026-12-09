"""SQLAlchemy 2.0 repository functions for CampaignAlert persistence."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Campaign, CampaignAlert


def get_existing_alert_keys(db: Session, *, user_id: int | None = None) -> set[tuple[int, str]]:
    """Return existing (campaign_id, alert_type) pairs scoped to user_id."""
    stmt = select(CampaignAlert.campaign_id, CampaignAlert.alert_type).join(
        Campaign, CampaignAlert.campaign_id == Campaign.id
    )
    if user_id is not None:
        stmt = stmt.where(Campaign.user_id == user_id)
    rows = db.execute(stmt).all()
    return {(int(cid), str(atype)) for cid, atype in rows}


def create_alerts_bulk(db: Session, alerts: list[CampaignAlert]) -> int:
    """Persist new CampaignAlert rows and return count inserted."""
    if not alerts:
        return 0
    db.add_all(alerts)
    db.commit()
    return len(alerts)


def list_alerts(
    db: Session,
    *,
    user_id: int | None = None,
    severity: str | None = None,
    campaign_id: int | None = None,
    is_read: bool | None = None,
) -> list[CampaignAlert]:
    """Retrieve alerts with eager-loaded campaign & platform, scoped to user_id."""
    stmt = (
        select(CampaignAlert)
        .join(Campaign, CampaignAlert.campaign_id == Campaign.id)
        .options(joinedload(CampaignAlert.campaign).joinedload(Campaign.platform))
        .order_by(CampaignAlert.is_read.asc(), CampaignAlert.created_at.desc(), CampaignAlert.id.desc())
    )

    if user_id is not None:
        stmt = stmt.where(Campaign.user_id == user_id)
    if severity:
        stmt = stmt.where(CampaignAlert.severity == severity.strip().lower())
    if campaign_id is not None:
        stmt = stmt.where(CampaignAlert.campaign_id == campaign_id)
    if is_read is not None:
        stmt = stmt.where(CampaignAlert.is_read.is_(is_read))

    return list(db.scalars(stmt).all())


def get_alert_by_id(
    db: Session,
    alert_id: int,
    *,
    user_id: int | None = None,
) -> CampaignAlert | None:
    """Return a single CampaignAlert owned by user_id, or None."""
    stmt = (
        select(CampaignAlert)
        .join(Campaign, CampaignAlert.campaign_id == Campaign.id)
        .options(joinedload(CampaignAlert.campaign).joinedload(Campaign.platform))
        .where(CampaignAlert.id == alert_id)
    )
    if user_id is not None:
        stmt = stmt.where(Campaign.user_id == user_id)
    return db.scalar(stmt)


def count_unread_alerts(db: Session, *, user_id: int | None = None) -> int:
    """Return unread alert count scoped to user_id in a single scalar query."""
    stmt = (
        select(func.count(CampaignAlert.id))
        .select_from(CampaignAlert)
        .join(Campaign, CampaignAlert.campaign_id == Campaign.id)
        .where(CampaignAlert.is_read.is_(False))
    )
    if user_id is not None:
        stmt = stmt.where(Campaign.user_id == user_id)
    return int(db.scalar(stmt) or 0)


def save_alert(db: Session, alert: CampaignAlert, *, user_id: int | None = None) -> CampaignAlert:
    """Commit updates to a CampaignAlert and return the refreshed entity."""
    db.add(alert)
    db.commit()
    reloaded = get_alert_by_id(db, alert.id, user_id=user_id)
    assert reloaded is not None
    return reloaded
