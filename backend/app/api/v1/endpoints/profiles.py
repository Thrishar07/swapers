from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_profile, get_optional_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.listing import ListingOut
from app.schemas.profile import ProfilePrivate, ProfilePublic, ProfileUpdate
from app.services import listing_service

router = APIRouter(prefix="/profiles", tags=["Profiles"])


@router.get("/me", response_model=ProfilePrivate, summary="Get signed-in user's profile")
def read_my_profile(current_profile: Profile = Depends(get_current_profile)) -> Profile:
    return current_profile


@router.patch("/me", response_model=ProfilePrivate, summary="Update signed-in user's profile")
def update_my_profile(
    payload: ProfileUpdate,
    current_profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Profile:
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(current_profile, field, value)
    db.commit()
    db.refresh(current_profile)
    return current_profile


@router.get("/{user_id}", response_model=ProfilePublic, summary="Get public user profile")
def read_public_profile(user_id: UUID, db: Session = Depends(get_db)) -> Profile:
    profile = db.get(Profile, user_id)
    if not profile or profile.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PROFILE_NOT_FOUND", "message": "User profile not found."},
        )
    return profile


@router.get(
    "/{user_id}/listings",
    response_model=list[ListingOut],
    summary="List active items owned by a user",
)
def read_user_listings(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: Profile | None = Depends(get_optional_profile),
) -> list[ListingOut]:
    profile = db.get(Profile, user_id)
    if not profile or profile.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PROFILE_NOT_FOUND", "message": "User profile not found."},
        )
    return listing_service.get_user_public_listings(db, user_id, current_user)
