from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.listing import ListingOut
from app.schemas.profile import ProfilePublic

TradeStatusType = Literal[
    "pending", "negotiating", "accepted", "confirmed", "completed", "cancelled", "expired"
]
OfferStatusType = Literal["open", "accepted", "rejected", "superseded"]


class TradeCreate(BaseModel):
    offered_listing_ids: list[UUID] = Field(..., min_length=1, max_length=6)
    requested_listing_ids: list[UUID] = Field(..., min_length=1, max_length=6)
    message: str = Field(default="", max_length=1000)
    meetup_location: str | None = Field(default=None, max_length=250)
    meetup_at: datetime | None = None


class TradeCounterOfferIn(BaseModel):
    offered_listing_ids: list[UUID] = Field(..., min_length=1, max_length=6)
    requested_listing_ids: list[UUID] = Field(..., min_length=1, max_length=6)
    message: str = Field(default="", max_length=1000)
    meetup_location: str | None = Field(default=None, max_length=250)
    meetup_at: datetime | None = None


class TradeCompleteIn(BaseModel):
    meetup_location: str | None = Field(default=None, max_length=250)
    meetup_at: datetime | None = None


class TradeActionMessageIn(BaseModel):
    reason: str = Field(default="", max_length=500)


class TradeItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    listing_id: UUID
    from_user_id: UUID
    to_user_id: UUID
    is_active: bool
    listing: ListingOut | None = None


class TradeOfferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trade_id: UUID
    proposed_by_id: UUID
    proposed_by: ProfilePublic | None = None
    snapshot: dict
    message: str
    status: OfferStatusType
    created_at: datetime


class TradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trade_type: Literal["direct", "cycle"]
    cycle_id: UUID | None
    initiator_id: UUID
    responder_id: UUID | None
    initiator: ProfilePublic | None = None
    responder: ProfilePublic | None = None
    status: TradeStatusType
    current_turn_user_id: UUID | None
    initiator_confirmed_handoff: bool
    responder_confirmed_handoff: bool
    meetup_location: str | None
    meetup_at: datetime | None
    expires_at: datetime | None
    items: list[TradeItemOut] = Field(default_factory=list)
    offers: list[TradeOfferOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
