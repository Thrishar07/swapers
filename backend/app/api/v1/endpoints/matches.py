from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.match import DirectMatchOut, MatchRecomputeOut
from app.services import matching_service

router = APIRouter(prefix="/matches", tags=["Direct Matching"])


@router.get(
    "/direct",
    response_model=list[DirectMatchOut],
    summary="List ranked direct 2-person barter recommendations",
)
def list_direct_matches(
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[DirectMatchOut]:
    return matching_service.get_direct_matches_for_user(db, current_user, auto_compute=True)


@router.post(
    "/direct/recompute",
    response_model=MatchRecomputeOut,
    summary="Recompute direct barter matches for the current user's active listings",
)
@limiter.limit("15/minute")
def recompute_direct_matches(
    request: Request,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> MatchRecomputeOut:
    items, notifications_created = matching_service.recompute_direct_matches(db, current_user)
    return MatchRecomputeOut(
        matches_found=len(items),
        notifications_created=notifications_created,
        items=items,
    )
