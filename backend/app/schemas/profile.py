from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ContactPreference = Literal["in_app", "email", "phone"]


class ProfilePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str
    bio: str
    avatar_url: str | None
    city: str
    reputation_score: float
    completed_trades_count: int
    phone_verified: bool
    created_at: datetime


class ProfilePrivate(ProfilePublic):
    latitude: float | None
    longitude: float | None
    contact_preference: ContactPreference
    role: str
    is_suspended: bool
    updated_at: datetime


class ProfileUpdate(BaseModel):
    """Explicitly excludes role, reputation_score, and is_suspended to prevent self-promotion."""

    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    bio: str | None = Field(default=None, max_length=600)
    avatar_url: str | None = Field(default=None, max_length=1000)
    city: str | None = Field(default=None, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    contact_preference: ContactPreference | None = None
