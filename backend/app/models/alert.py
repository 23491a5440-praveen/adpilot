"""CampaignAlert ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.campaign import Campaign


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class CampaignAlert(Base):
    """Alert generated for overspending or underperforming campaigns."""

    __tablename__ = "campaign_alerts"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('info', 'warning', 'critical')",
            name="ck_alerts_severity",
        ),
        Index("ix_alerts_campaign_read", "campaign_id", "is_read"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    alert_message: Mapped[str] = mapped_column(String(500), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="warning",
        index=True,
    )
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        server_default=func.current_timestamp(),
    )

    campaign: Mapped["Campaign"] = relationship(back_populates="alerts")

    def __repr__(self) -> str:
        return (
            f"<CampaignAlert(id={self.id}, campaign_id={self.campaign_id}, "
            f"alert_type={self.alert_type!r}, severity={self.severity!r})>"
        )
