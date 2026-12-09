"""CampaignPerformanceMetric ORM model."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.campaign import Campaign


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class CampaignPerformanceMetric(Base):
    """Simulated daily advertising performance metrics for a campaign."""

    __tablename__ = "campaign_performance_metrics"
    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "recorded_date",
            name="uq_campaign_metrics_campaign_date",
        ),
        CheckConstraint("impressions >= 0", name="ck_metrics_impressions_non_negative"),
        CheckConstraint("clicks >= 0", name="ck_metrics_clicks_non_negative"),
        CheckConstraint("clicks <= impressions", name="ck_metrics_clicks_lte_impressions"),
        CheckConstraint("spend >= 0", name="ck_metrics_spend_non_negative"),
        CheckConstraint("conversions >= 0", name="ck_metrics_conversions_non_negative"),
        CheckConstraint(
            "simulated_revenue >= 0",
            name="ck_metrics_simulated_revenue_non_negative",
        ),
        Index("ix_metrics_campaign_recorded_date", "campaign_id", "recorded_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    spend: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    conversions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    simulated_revenue: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        server_default=func.current_timestamp(),
    )

    campaign: Mapped["Campaign"] = relationship(back_populates="metrics")

    def __repr__(self) -> str:
        return (
            f"<CampaignPerformanceMetric(id={self.id}, campaign_id={self.campaign_id}, "
            f"recorded_date={self.recorded_date})>"
        )
