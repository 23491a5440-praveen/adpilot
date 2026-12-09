"""SQLAlchemy 2.0 data-access functions for campaigns and platforms."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import AdvertisingPlatform, Campaign


def get_platform_by_id(db: Session, platform_id: int) -> AdvertisingPlatform | None:
    """Return an AdvertisingPlatform by ID, or None if not found."""
    return db.get(AdvertisingPlatform, platform_id)


def get_campaign_by_id(
    db: Session,
    campaign_id: int,
    *,
    user_id: int | None = None,
) -> Campaign | None:
    """Return a Campaign with its platform relationship eagerly loaded, scoped to owner."""
    stmt = (
        select(Campaign)
        .options(joinedload(Campaign.platform))
        .where(Campaign.id == campaign_id)
    )
    if user_id is not None:
        stmt = stmt.where(Campaign.user_id == user_id)
    return db.scalar(stmt)


def list_campaigns(
    db: Session,
    *,
    user_id: int,
    page: int,
    page_size: int,
    platform_id: int | None = None,
    platform: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> tuple[list[Campaign], int]:
    """Return paginated campaigns owned by user_id matching filters."""
    filters = [Campaign.user_id == user_id]

    if platform_id is not None:
        filters.append(Campaign.platform_id == platform_id)

    if platform:
        cleaned_platform = platform.strip().lower()
        if cleaned_platform:
            filters.append(
                or_(
                    func.lower(AdvertisingPlatform.code) == cleaned_platform,
                    func.lower(AdvertisingPlatform.name) == cleaned_platform,
                )
            )

    if status:
        filters.append(Campaign.status == status.strip().lower())

    if search:
        cleaned_search = search.strip()
        if cleaned_search:
            filters.append(Campaign.name.ilike(f"%{cleaned_search}%"))

    count_stmt = select(func.count(Campaign.id)).select_from(Campaign)
    data_stmt = select(Campaign).options(joinedload(Campaign.platform))

    if platform and platform.strip():
        count_stmt = count_stmt.join(Campaign.platform)
        data_stmt = data_stmt.join(Campaign.platform)

    if filters:
        count_stmt = count_stmt.where(*filters)
        data_stmt = data_stmt.where(*filters)

    total = db.scalar(count_stmt) or 0

    offset = (page - 1) * page_size
    data_stmt = (
        data_stmt.order_by(Campaign.id.desc())
        .offset(offset)
        .limit(page_size)
    )
    items = list(db.scalars(data_stmt).all())
    return items, total


def create_campaign(db: Session, campaign: Campaign) -> Campaign:
    """Persist a new Campaign and reload it with platform info."""
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    reloaded = get_campaign_by_id(db, campaign.id)
    assert reloaded is not None
    return reloaded


def save_campaign(db: Session, campaign: Campaign) -> Campaign:
    """Commit modifications to an existing Campaign and reload with platform info."""
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    reloaded = get_campaign_by_id(db, campaign.id)
    assert reloaded is not None
    return reloaded


def delete_campaign(db: Session, campaign: Campaign) -> None:
    """Delete a Campaign and commit (cascades child records via ORM/DB FK)."""
    db.delete(campaign)
    db.commit()
