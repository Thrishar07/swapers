from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

ALLOWED_CYCLE_STATUSES = (
    "suggested",
    "pending_approvals",
    "confirmed",
    "completed",
    "cancelled",
    "expired",
)
ALLOWED_CYCLE_DECISIONS = ("pending", "accepted", "rejected")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BarterCycle(Base):
    __tablename__ = "barter_cycles"
    __table_args__ = (
        CheckConstraint("cycle_length >= 3 AND cycle_length <= 5", name="chk_cycle_length"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in ALLOWED_CYCLE_STATUSES)})",
            name="chk_cycle_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    canonical_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    cycle_length: Mapped[int] = mapped_column(Integer, nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    min_edge_score: Mapped[float] = mapped_column(Float, nullable=False)
    avg_edge_score: Mapped[float] = mapped_column(Float, nullable=False)
    value_fairness_score: Mapped[float] = mapped_column(Float, nullable=False)
    geo_score: Mapped[float] = mapped_column(Float, nullable=False)
    max_distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="suggested", nullable=False, index=True)
    explanation: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    participants: Mapped[list["BarterCycleParticipant"]] = relationship(
        "BarterCycleParticipant",
        back_populates="cycle",
        cascade="all, delete-orphan",
        order_by="BarterCycleParticipant.hop_order",
    )


class BarterCycleParticipant(Base):
    __tablename__ = "barter_cycle_participants"
    __table_args__ = (
        UniqueConstraint("cycle_id", "user_id", name="uq_cycle_user"),
        UniqueConstraint("cycle_id", "hop_order", name="uq_cycle_hop"),
        UniqueConstraint("cycle_id", "offered_listing_id", name="uq_cycle_offered"),
        CheckConstraint(
            f"decision IN ({', '.join(repr(d) for d in ALLOWED_CYCLE_DECISIONS)})",
            name="chk_cycle_decision",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    cycle_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("barter_cycles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offered_listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    receives_listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False
    )
    hop_order: Mapped[int] = mapped_column(Integer, nullable=False)
    edge_score: Mapped[float] = mapped_column(Float, nullable=False)
    edge_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    decision: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    handoff_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    cycle: Mapped["BarterCycle"] = relationship("BarterCycle", back_populates="participants")
    user = relationship("Profile", foreign_keys=[user_id])
    offered_listing = relationship("Listing", foreign_keys=[offered_listing_id])
    receives_listing = relationship("Listing", foreign_keys=[receives_listing_id])
