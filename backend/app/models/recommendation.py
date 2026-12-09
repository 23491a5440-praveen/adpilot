"""BudgetRecommendation ORM model."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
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
    from app.models.campaign import Campaign


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BudgetRecommendation(Base):
    """Transparent rule-based budget recommendation for a campaign."""

    __tablename__ = "budget_recommendations"
    __table_args__ = (
        CheckConstraint(
            "current_budget > 0",
            name="ck_recommendations_current_budget_positive",
        ),
        CheckConstraint(
            "recommended_budget >= 0",
            name="ck_recommendations_recommended_budget_non_negative",
        ),
        CheckConstraint(
            "status IN ('pending', 'applied', 'dismissed')",
            name="ck_recommendations_status",
        ),
        Index("ix_recommendations_campaign_status", "campaign_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    current_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    recommended_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    recommendation_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    rule_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="RULE_BASED",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        server_default=func.current_timestamp(),
    )

    campaign: Mapped["Campaign"] = relationship(back_populates="recommendations")

    def __repr__(self) -> str:
        return (
            f"<BudgetRecommendation(id={self.id}, campaign_id={self.campaign_id}, "
            f"rule_code={self.rule_code!r})>"
        )
