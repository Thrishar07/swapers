from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_profile, get_optional_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.common import PaginatedResponse
from app.schemas.listing import (
    CategoryType,
    ConditionType,
    ListingCreate,
    ListingImageIn,
    ListingImageOut,
    ListingOut,
    ListingUpdate,
    WantedPreferenceIn,
)
from app.services import listing_service

router = APIRouter(prefix="/listings", tags=["Listings"])


@router.get("", response_model=PaginatedResponse[ListingOut], summary="Browse and filter marketplace listings")
def browse(
    q: str | None = Query(default=None, max_length=120),
    category: CategoryType | None = None,
    condition: ConditionType | None = None,
    city: str | None = Query(default=None, max_length=100),
    min_value: float | None = Query(default=None, ge=0),
    max_value: float | None = Query(default=None, ge=0),
    sort: Literal["newest", "value_asc", "value_desc", "relevance"] = "newest",
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: Profile | None = Depends(get_optional_profile),
) -> PaginatedResponse[ListingOut]:
    items, total = listing_service.browse_listings(
        db,
        q=q,
        category=category,
        condition=condition,
        city=city,
        min_value=min_value,
        max_value=max_value,
        sort=sort,
        limit=limit,
        offset=offset,
        current_user=current_user,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/me", response_model=list[ListingOut], summary="List current user's listings")
def my_listings(
    listing_status: str | None = Query(default=None, alias="status"),
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[ListingOut]:
    return listing_service.get_my_listings(db, current_user, status_filter=listing_status)


@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED, summary="Create a new listing")
def create(
    payload: ListingCreate,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ListingOut:
    return listing_service.create_listing(db, current_user, payload)


@router.get("/{listing_id}", response_model=ListingOut, summary="Get listing details")
def detail(
    listing_id: UUID,
    db: Session = Depends(get_db),
    current_user: Profile | None = Depends(get_optional_profile),
) -> ListingOut:
    return listing_service.get_listing_or_404(db, listing_id, current_user)


@router.patch("/{listing_id}", response_model=ListingOut, summary="Update an existing listing")
def update(
    listing_id: UUID,
    payload: ListingUpdate,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ListingOut:
    return listing_service.update_listing(db, listing_id, current_user, payload)


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Archive/remove a listing")
def delete(
    listing_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Response:
    listing_service.delete_listing(db, listing_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{listing_id}/wanted", response_model=ListingOut, summary="Replace wanted item preferences")
def update_wanted(
    listing_id: UUID,
    wants: list[WantedPreferenceIn],
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ListingOut:
    return listing_service.replace_wanted_preferences(db, listing_id, current_user, wants)


@router.post(
    "/{listing_id}/images",
    response_model=ListingImageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register an uploaded image for a listing",
)
def add_image(
    listing_id: UUID,
    payload: ListingImageIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ListingImageOut:
    return listing_service.add_listing_image(db, listing_id, current_user, payload)


@router.delete(
    "/{listing_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove an image from a listing",
)
def delete_image(
    listing_id: UUID,
    image_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Response:
    listing_service.remove_listing_image(db, listing_id, image_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
