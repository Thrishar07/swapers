from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.cycle import BarterCycleOut, CycleDiscoverOut, CycleRespondIn
from app.services import cycle_service

router = APIRouter(prefix="/cycles", tags=["Multi-Person Cycles"])


@router.get("", response_model=list[BarterCycleOut], summary="List barter cycles involving the current user")
def list_my_cycles(
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[BarterCycleOut]:
    return cycle_service.list_cycles_for_user(db, current_user)


@router.post(
    "/discover",
    response_model=CycleDiscoverOut,
    summary="Run bounded NetworkX cycle detection (3-5 participants) for the current user",
)
@limiter.limit("10/minute")
def discover_cycles(
    request: Request,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> CycleDiscoverOut:
    items, new_saved, expired_updated = cycle_service.discover_cycles_for_user(db, current_user)
    return CycleDiscoverOut(
        cycles_found=len(items),
        new_cycles_saved=new_saved,
        expired_updated=expired_updated,
        items=items,
    )


@router.get("/{cycle_id}", response_model=BarterCycleOut, summary="Get cycle graph details and participant approvals")
def get_cycle(
    cycle_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> BarterCycleOut:
    return cycle_service.get_cycle_detail(db, cycle_id, current_user)


@router.post(
    "/{cycle_id}/initiate",
    response_model=BarterCycleOut,
    summary="Invite all participants in a suggested cycle for unanimous approval",
)
def initiate_cycle(
    cycle_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> BarterCycleOut:
    return cycle_service.initiate_cycle(db, cycle_id, current_user)


@router.post(
    "/{cycle_id}/respond",
    response_model=BarterCycleOut,
    summary="Accept or reject a pending multi-person barter cycle invitation",
)
def respond_cycle(
    cycle_id: UUID,
    payload: CycleRespondIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> BarterCycleOut:
    return cycle_service.respond_to_cycle(db, cycle_id, current_user, payload.decision)


@router.post(
    "/{cycle_id}/confirm-handoff",
    response_model=BarterCycleOut,
    summary="Confirm in-person handoff; completes cycle once every participant confirms",
)
def confirm_handoff(
    cycle_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> BarterCycleOut:
    return cycle_service.confirm_cycle_handoff(db, cycle_id, current_user)


@router.post(
    "/{cycle_id}/cancel",
    response_model=BarterCycleOut,
    summary="Cancel a cycle and release any reserved items",
)
def cancel_cycle(
    cycle_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> BarterCycleOut:
    return cycle_service.cancel_cycle(db, cycle_id, current_user)
