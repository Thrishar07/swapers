from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.listing import ListingOut
from app.services import listing_service

router = APIRouter(prefix="/saved", tags=["Saved Listings"])


@router.get("", response_model=list[ListingOut], summary="List saved/bookmarked items")
def list_saved(
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[ListingOut]:
    return listing_service.list_saved_listings(db, current_user)


@router.post("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Bookmark a listing")
def save(
    listing_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Response:
    listing_service.save_listing(db, current_user, listing_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a bookmark")
def unsave(
    listing_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Response:
    listing_service.unsave_listing(db, current_user, listing_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
