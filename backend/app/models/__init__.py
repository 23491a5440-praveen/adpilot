"""SQLAlchemy ORM models package.

Importing this package registers all models on Base.metadata for Alembic.
"""

from app.models.alert import CampaignAlert
from app.models.campaign import Campaign
from app.models.metric import CampaignPerformanceMetric
from app.models.password_reset_token import PasswordResetToken
from app.models.platform import AdvertisingPlatform
from app.models.recommendation import BudgetRecommendation
from app.models.revoked_token import RevokedToken
from app.models.user import User

__all__ = [
    "User",
    "RevokedToken",
    "PasswordResetToken",
    "AdvertisingPlatform",
    "Campaign",
    "CampaignPerformanceMetric",
    "BudgetRecommendation",
    "CampaignAlert",
]
