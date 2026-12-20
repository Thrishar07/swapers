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
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

ALLOWED_CATEGORIES = (
    "electronics",
    "books_education",
    "clothing_accessories",
    "furniture",
    "sports_fitness",
    "home_appliances",
    "musical_instruments",
    "toys_games",
    "other",
)

ALLOWED_CONDITIONS = ("new", "like_new", "good", "fair")
ALLOWED_LISTING_STATUSES = ("available", "reserved", "traded", "archived", "removed")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint(
            f"category IN ({', '.join(repr(c) for c in ALLOWED_CATEGORIES)})",
            name="chk_listing_category",
        ),
        CheckConstraint(
            f"condition IN ({', '.join(repr(c) for c in ALLOWED_CONDITIONS)})",
            name="chk_listing_condition",
        ),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in ALLOWED_LISTING_STATUSES)})",
            name="chk_listing_status",
        ),
        CheckConstraint("approx_value IS NULL OR approx_value >= 0", name="chk_listing_value_nonneg"),
        CheckConstraint("search_radius_km >= 1 AND search_radius_km <= 500", name="chk_listing_radius"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    condition: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="available", nullable=False, index=True)
    approx_value: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    search_radius_km: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    tags: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=list, nullable=False
    )
    ai_valuation: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    reserved_by_trade_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    owner: Mapped["Profile"] = relationship("Profile", back_populates="listings")
    images: Mapped[list["ListingImage"]] = relationship(
        "ListingImage",
        back_populates="listing",
        cascade="all, delete-orphan",
        order_by="ListingImage.sort_order",
    )
    wanted_preferences: Mapped[list["WantedPreference"]] = relationship(
        "WantedPreference",
        back_populates="listing",
        cascade="all, delete-orphan",
    )


class ListingImage(Base):
    __tablename__ = "listing_images"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    public_url: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    listing: Mapped["Listing"] = relationship("Listing", back_populates="images")


class WantedPreference(Base):
    __tablename__ = "wanted_preferences"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    desired_title: Mapped[str] = mapped_column(String(120), nullable=False)
    desired_category: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    desired_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    min_condition: Mapped[str | None] = mapped_column(String(20), nullable=True)
    approx_value_min: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    approx_value_max: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    listing: Mapped["Listing"] = relationship("Listing", back_populates="wanted_preferences")


class SavedListing(Base):
    __tablename__ = "saved_listings"

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    )
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("listings.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["Profile"] = relationship("Profile", back_populates="saved_items")
    listing: Mapped["Listing"] = relationship("Listing")
