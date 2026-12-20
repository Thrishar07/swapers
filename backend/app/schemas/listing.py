from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.profile import ProfilePublic

CategoryType = Literal[
    "electronics",
    "books_education",
    "clothing_accessories",
    "furniture",
    "sports_fitness",
    "home_appliances",
    "musical_instruments",
    "toys_games",
    "other",
]
ConditionType = Literal["new", "like_new", "good", "fair"]
ListingStatusType = Literal["available", "reserved", "traded", "archived", "removed"]


class WantedPreferenceIn(BaseModel):
    desired_title: str = Field(..., min_length=2, max_length=120)
    desired_category: CategoryType | None = None
    desired_description: str = Field(default="", max_length=500)
    min_condition: ConditionType | None = None
    approx_value_min: float | None = Field(default=None, ge=0)
    approx_value_max: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_range(self):
        if (
            self.approx_value_min is not None
            and self.approx_value_max is not None
            and self.approx_value_max < self.approx_value_min
        ):
            raise ValueError("approx_value_max must be greater than or equal to approx_value_min")
        return self


class WantedPreferenceOut(WantedPreferenceIn):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    listing_id: UUID
    created_at: datetime


class ListingImageIn(BaseModel):
    storage_path: str = Field(..., min_length=3, max_length=500)
    public_url: str = Field(..., min_length=8, max_length=1000)
    sort_order: int = Field(default=0, ge=0, le=20)
    is_primary: bool = False


class ListingImageOut(ListingImageIn):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    listing_id: UUID
    created_at: datetime


class ListingCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    description: str = Field(..., min_length=10, max_length=3000)
    category: CategoryType
    condition: ConditionType
    approx_value: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    city: str = Field(..., min_length=2, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    search_radius_km: int = Field(default=25, ge=1, le=500)
    tags: list[str] = Field(default_factory=list, max_length=12)
    wanted_preferences: list[WantedPreferenceIn] = Field(default_factory=list, max_length=10)
    images: list[ListingImageIn] = Field(default_factory=list, max_length=8)


class ListingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, min_length=10, max_length=3000)
    category: CategoryType | None = None
    condition: ConditionType | None = None
    status: Literal["available", "archived"] | None = None
    approx_value: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    search_radius_km: int | None = Field(default=None, ge=1, le=500)
    tags: list[str] | None = Field(default=None, max_length=12)


class ListingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    title: str
    description: str
    category: CategoryType
    condition: ConditionType
    status: ListingStatusType
    approx_value: float | None
    currency: str
    city: str
    latitude: float | None
    longitude: float | None
    search_radius_km: int
    tags: list[str]
    ai_valuation: dict | None = None
    images: list[ListingImageOut] = Field(default_factory=list)
    wanted_preferences: list[WantedPreferenceOut] = Field(default_factory=list)
    owner: ProfilePublic | None = None
    is_saved: bool = False
    created_at: datetime
    updated_at: datetime
