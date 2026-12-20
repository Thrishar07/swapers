from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint("contact_preference IN ('in_app', 'email', 'phone')", name="chk_profile_contact_pref"),
        CheckConstraint("role IN ('user', 'moderator', 'admin')", name="chk_profile_role"),
        CheckConstraint("reputation_score >= 0 AND reputation_score <= 5", name="chk_profile_reputation"),
        CheckConstraint("completed_trades_count >= 0", name="chk_profile_completed_trades"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    bio: Mapped[str] = mapped_column(Text, default="", nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    contact_preference: Mapped[str] = mapped_column(String(20), default="in_app", nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)
    reputation_score: Mapped[float] = mapped_column(Numeric(3, 2), default=0.0, nullable=False)
    completed_trades_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    listings: Mapped[list["Listing"]] = relationship(
        "Listing", back_populates="owner", cascade="all, delete-orphan"
    )
    saved_items: Mapped[list["SavedListing"]] = relationship(
        "SavedListing", back_populates="user", cascade="all, delete-orphan"
    )
