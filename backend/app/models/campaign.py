import uuid
from datetime import date, datetime

from sqlalchemy import CHAR, REAL, BigInteger, Boolean, Date, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    platform_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("platforms.id", ondelete="CASCADE")
    )
    source_page_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("pages.id"))
    dedup_key: Mapped[str] = mapped_column(CHAR(64), unique=True)
    name: Mapped[str] = mapped_column(Text)
    campaign_type: Mapped[str] = mapped_column(Text, ForeignKey("categories.slug"), default="other")
    summary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    action_required: Mapped[str | None] = mapped_column(Text)
    reward_text: Mapped[str | None] = mapped_column(Text)
    reward_value_usd: Mapped[float | None] = mapped_column(REAL)
    reward_currency: Mapped[str | None] = mapped_column(Text)
    reward_type: Mapped[str | None] = mapped_column(Text)
    deposit_required: Mapped[bool | None] = mapped_column(Boolean)
    deposit_min_usd: Mapped[float | None] = mapped_column(REAL)
    minimum_trade_usd: Mapped[float | None] = mapped_column(REAL)
    minimum_volume_usd: Mapped[float | None] = mapped_column(REAL)
    kyc_required: Mapped[bool | None] = mapped_column(Boolean)
    geo_restrictions: Mapped[list] = mapped_column(JSONB, default=list)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    estimated_time_hours: Mapped[float | None] = mapped_column(REAL)
    difficulty: Mapped[str | None] = mapped_column(Text)
    lockup_days: Mapped[float | None] = mapped_column(REAL)
    withdrawal_restrictions: Mapped[str | None] = mapped_column(Text)
    roi_percent: Mapped[float | None] = mapped_column(REAL)
    roi_rating: Mapped[str | None] = mapped_column(Text)
    estimated_profit_usd: Mapped[float | None] = mapped_column(REAL)
    risk_score: Mapped[float | None] = mapped_column(REAL)
    quality_score: Mapped[float | None] = mapped_column(REAL)
    confidence: Mapped[float] = mapped_column(REAL, default=0.0)
    extraction_method: Mapped[str] = mapped_column(Text, default="deterministic")
    llm_provider: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="active")
    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())

    platform = relationship("Platform", lazy="joined")


class CampaignHistory(Base):
    __tablename__ = "campaign_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE")
    )
    change_type: Mapped[str] = mapped_column(Text)
    old_value: Mapped[dict | None] = mapped_column(JSONB)
    new_value: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
