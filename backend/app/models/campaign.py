"""Campaign ORM model."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.alert import CampaignAlert
    from app.models.metric import CampaignPerformanceMetric
    from app.models.platform import AdvertisingPlatform
    from app.models.recommendation import BudgetRecommendation
    from app.models.user import User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Campaign(Base):
    """Advertising campaign belonging to an AdvertisingPlatform."""

    __tablename__ = "campaigns"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'active', 'paused', 'completed')",
            name="ck_campaigns_status",
        ),
        CheckConstraint(
            "objective IN ('awareness', 'traffic', 'conversions')",
            name="ck_campaigns_objective",
        ),
        CheckConstraint("total_budget > 0", name="ck_campaigns_total_budget_positive"),
        CheckConstraint("daily_budget > 0", name="ck_campaigns_daily_budget_positive"),
        CheckConstraint(
            "daily_budget <= total_budget",
            name="ck_campaigns_daily_within_total",
        ),
        CheckConstraint("end_date >= start_date", name="ck_campaigns_valid_dates"),
        Index("ix_campaigns_platform_status", "platform_id", "status"),
        Index("ix_campaigns_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", name="fk_campaigns_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("advertising_platforms.id", ondelete="NO ACTION"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="draft",
        index=True,
    )
    objective: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="conversions",
    )
    total_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    daily_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        server_default=func.current_timestamp(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.current_timestamp(),
    )

    owner: Mapped["User"] = relationship(back_populates="campaigns")
    platform: Mapped["AdvertisingPlatform"] = relationship(back_populates="campaigns")
    metrics: Mapped[list["CampaignPerformanceMetric"]] = relationship(
        back_populates="campaign",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    recommendations: Mapped[list["BudgetRecommendation"]] = relationship(
        back_populates="campaign",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    alerts: Mapped[list["CampaignAlert"]] = relationship(
        back_populates="campaign",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Campaign(id={self.id}, name={self.name!r}, status={self.status!r})>"
