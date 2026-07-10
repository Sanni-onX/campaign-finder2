import uuid
from datetime import datetime

from sqlalchemy import REAL, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Platform(Base):
    __tablename__ = "platforms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    website_url: Mapped[str] = mapped_column(Text)
    industry: Mapped[str] = mapped_column(Text, default="unknown")
    country: Mapped[str | None] = mapped_column(Text)
    socials: Mapped[dict] = mapped_column(JSONB, default=dict)
    priority: Mapped[int] = mapped_column(SmallInteger, default=3)
    trust_score: Mapped[float] = mapped_column(REAL, default=0.5)
    risk_score: Mapped[float] = mapped_column(REAL, default=0.5)
    popularity: Mapped[float] = mapped_column(REAL, default=0.0)
    campaign_count: Mapped[int] = mapped_column(default=0)
    avg_reward_usd: Mapped[float | None] = mapped_column(REAL)
    campaign_frequency_per_month: Mapped[float | None] = mapped_column(REAL)
    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_crawled_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
