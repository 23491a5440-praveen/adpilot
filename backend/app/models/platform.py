"""AdvertisingPlatform ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.campaign import Campaign


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AdvertisingPlatform(Base):
    """Supported advertising platforms (e.g., Google Ads, Instagram, YouTube)."""

    __tablename__ = "advertising_platforms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        server_default=func.current_timestamp(),
    )

    campaigns: Mapped[list["Campaign"]] = relationship(
        back_populates="platform",
    )

    def __repr__(self) -> str:
        return f"<AdvertisingPlatform(id={self.id}, code={self.code!r}, name={self.name!r})>"
