from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class GovernanceMapping(Base):
    __tablename__ = "governance_mappings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), nullable=False, index=True)
    finding_id: Mapped[int | None] = mapped_column(ForeignKey("findings.id"), nullable=True, index=True)
    governance_area: Mapped[str] = mapped_column(String(128), nullable=False)
    rbi_aligned_area: Mapped[str] = mapped_column(Text, nullable=False)
    sebi_aligned_area: Mapped[str] = mapped_column(Text, nullable=False)
    ifsca_aligned_area: Mapped[str] = mapped_column(Text, nullable=False)
    mapping_type: Mapped[str] = mapped_column(String(64), default="Potential alignment area", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    asset = relationship("Asset", back_populates="governance_mappings")
    finding = relationship("Finding")
