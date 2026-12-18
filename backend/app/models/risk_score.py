from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RiskScore(Base):
    __tablename__ = "risk_scores"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), nullable=False, index=True)
    internet_exposure_score: Mapped[float] = mapped_column(Float, nullable=False)
    crypto_weakness_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidentiality_horizon_score: Mapped[float] = mapped_column(Float, nullable=False)
    business_criticality_score: Mapped[float] = mapped_column(Float, nullable=False)
    crypto_agility_score: Mapped[float] = mapped_column(Float, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_label: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    asset = relationship("Asset", back_populates="risk_scores")