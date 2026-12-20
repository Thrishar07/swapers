from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

ALLOWED_TRADE_STATUSES = (
    "pending",
    "negotiating",
    "accepted",
    "confirmed",
    "completed",
    "cancelled",
    "expired",
)

ALLOWED_OFFER_STATUSES = ("open", "accepted", "rejected", "superseded")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Trade(Base):
    __tablename__ = "trades"
    __table_args__ = (
        CheckConstraint("trade_type IN ('direct', 'cycle')", name="chk_trade_type"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in ALLOWED_TRADE_STATUSES)})",
            name="chk_trade_status",
        ),
        CheckConstraint(
            "trade_type <> 'direct' OR (responder_id IS NOT NULL AND initiator_id <> responder_id)",
            name="chk_direct_trade_distinct_users",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    trade_type: Mapped[str] = mapped_column(String(20), default="direct", nullable=False)
    cycle_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    initiator_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responder_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    current_turn_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    initiator_confirmed_handoff: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    responder_confirmed_handoff: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    meetup_location: Mapped[str | None] = mapped_column(String(250), nullable=True)
    meetup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    initiator = relationship("Profile", foreign_keys=[initiator_id])
    responder = relationship("Profile", foreign_keys=[responder_id])
    items: Mapped[list["TradeItem"]] = relationship(
        "TradeItem", back_populates="trade", cascade="all, delete-orphan"
    )
    offers: Mapped[list["TradeOffer"]] = relationship(
        "TradeOffer",
        back_populates="trade",
        cascade="all, delete-orphan",
        order_by="desc(TradeOffer.created_at)",
    )


class TradeItem(Base):
    __tablename__ = "trade_items"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    trade_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    to_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    trade: Mapped["Trade"] = relationship("Trade", back_populates="items")
    listing = relationship("Listing")


class TradeOffer(Base):
    __tablename__ = "trade_offers"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in ALLOWED_OFFER_STATUSES)})",
            name="chk_offer_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    trade_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposed_by_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    snapshot: Mapped[dict] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=dict, nullable=False
    )
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    trade: Mapped["Trade"] = relationship("Trade", back_populates="offers")
    proposed_by = relationship("Profile", foreign_keys=[proposed_by_id])
