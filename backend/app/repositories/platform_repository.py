"""SQLAlchemy 2.0 queries for AdvertisingPlatform management."""

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import AdvertisingPlatform, Campaign


def list_platforms_with_counts(
    db: Session,
    *,
    user_id: int | None = None,
) -> list[dict]:
    """Return all advertising platforms with referencing campaign count for user_id."""
    join_cond = (
        and_(Campaign.platform_id == AdvertisingPlatform.id, Campaign.user_id == user_id)
        if user_id is not None
        else (Campaign.platform_id == AdvertisingPlatform.id)
    )

    stmt = (
        select(
            AdvertisingPlatform.id.label("id"),
            AdvertisingPlatform.code.label("code"),
            AdvertisingPlatform.name.label("name"),
            AdvertisingPlatform.description.label("description"),
            AdvertisingPlatform.is_active.label("is_active"),
            func.count(Campaign.id).label("campaign_count"),
        )
        .select_from(AdvertisingPlatform)
        .outerjoin(Campaign, join_cond)
        .group_by(
            AdvertisingPlatform.id,
            AdvertisingPlatform.code,
            AdvertisingPlatform.name,
            AdvertisingPlatform.description,
            AdvertisingPlatform.is_active,
        )
        .order_by(AdvertisingPlatform.id.asc())
    )
    rows = db.execute(stmt).mappings().all()
    return [dict(row) for row in rows]


def get_platform_with_count(
    db: Session,
    platform_id: int,
    *,
    user_id: int | None = None,
) -> dict | None:
    """Return a single platform with campaign count, or None if missing."""
    rows = [
        r
        for r in list_platforms_with_counts(db, user_id=user_id)
        if int(r["id"]) == platform_id
    ]
    return rows[0] if rows else None


def update_platform_active_status(
    db: Session,
    platform_id: int,
    *,
    is_active: bool,
    user_id: int | None = None,
) -> dict | None:
    """Update is_active on an AdvertisingPlatform and return updated summary."""
    platform = db.get(AdvertisingPlatform, platform_id)
    if platform is None:
        return None
    platform.is_active = is_active
    db.add(platform)
    db.commit()
    return get_platform_with_count(db, platform_id, user_id=user_id)
