from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DirectMatch(Base):
    __tablename__ = "direct_matches"
    __table_args__ = (
        CheckConstraint("source_listing_id <> target_listing_id", name="chk_direct_match_distinct"),
        CheckConstraint("forward_score >= 0 AND forward_score <= 1", name="chk_dm_forward"),
        CheckConstraint("reverse_score >= 0 AND reverse_score <= 1", name="chk_dm_reverse"),
        CheckConstraint("mutual_score >= 0 AND mutual_score <= 1", name="chk_dm_mutual"),
        UniqueConstraint("source_listing_id", "target_listing_id", name="uq_direct_match_pair"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    forward_score: Mapped[float] = mapped_column(Float, nullable=False)
    reverse_score: Mapped[float] = mapped_column(Float, nullable=False)
    mutual_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    explanation: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=False
    )
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    source_listing = relationship("Listing", foreign_keys=[source_listing_id])
    target_listing = relationship("Listing", foreign_keys=[target_listing_id])
