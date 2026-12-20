from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.listing import ListingOut


class DirectMatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_listing_id: UUID
    target_listing_id: UUID
    forward_score: float
    reverse_score: float
    mutual_score: float
    explanation: dict
    computed_at: datetime
    source_listing: ListingOut
    target_listing: ListingOut


class MatchRecomputeOut(BaseModel):
    matches_found: int
    notifications_created: int
    items: list[DirectMatchOut]
