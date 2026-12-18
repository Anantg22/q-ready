from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Vendor(Base):
    """A third party the organization depends on (CDN, payment gateway, core banking, cloud, HSM...).

    Post-quantum readiness combines scan evidence from the vendor's service endpoint with the vendor's own
    attestations, so the two can be compared.
    """

    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    service_endpoint: Mapped[str | None] = mapped_column(String(255), nullable=True)
    data_access: Mapped[str] = mapped_column(String(64), nullable=False)
    criticality: Mapped[str] = mapped_column(String(64), nullable=False)
    supported_asset_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    pq_roadmap: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    pq_target_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hybrid_tls_support: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    pq_signature_support: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    cbom_provided: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    crypto_agility_clause: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contract_renewal_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    scanner: Mapped[str | None] = mapped_column(String(64), nullable=True)
    scan_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    scan_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    latest_scan: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    organization = relationship("Organization", back_populates="vendors")
