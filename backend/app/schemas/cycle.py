from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.listing import ListingOut
from app.schemas.profile import ProfilePublic

CycleStatusType = Literal[
    "suggested", "pending_approvals", "confirmed", "completed", "cancelled", "expired"
]
CycleDecisionType = Literal["pending", "accepted", "rejected"]


class CycleParticipantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    offered_listing_id: UUID
    receives_listing_id: UUID
    hop_order: int
    edge_score: float
    edge_reason: str
    decision: CycleDecisionType
    handoff_confirmed: bool
    responded_at: datetime | None
    user: ProfilePublic | None = None
    offered_listing: ListingOut | None = None
    receives_listing: ListingOut | None = None


class BarterCycleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    canonical_hash: str
    cycle_length: int
    overall_score: float
    min_edge_score: float
    avg_edge_score: float
    value_fairness_score: float
    geo_score: float
    max_distance_km: float | None
    status: CycleStatusType
    explanation: dict
    expires_at: datetime | None
    participants: list[CycleParticipantOut]
    created_at: datetime
    updated_at: datetime


class CycleRespondIn(BaseModel):
    decision: Literal["accepted", "rejected"]


class CycleDiscoverOut(BaseModel):
    cycles_found: int
    new_cycles_saved: int
    expired_updated: int
    items: list[BarterCycleOut]
