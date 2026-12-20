from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.trade import (
    TradeActionMessageIn,
    TradeCompleteIn,
    TradeCounterOfferIn,
    TradeCreate,
    TradeOut,
    TradeStatusType,
)
from app.services import trade_service

router = APIRouter(prefix="/trades", tags=["Trades"])


@router.get("", response_model=list[TradeOut], summary="List trades involving the current user")
def list_my_trades(
    role: Literal["incoming", "outgoing"] | None = Query(default=None),
    trade_status: TradeStatusType | None = Query(default=None, alias="status"),
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[TradeOut]:
    return trade_service.list_trades(db, current_user, role=role, status_filter=trade_status)


@router.post(
    "",
    response_model=TradeOut,
    status_code=status.HTTP_201_CREATED,
    summary="Propose a new direct barter swap",
)
def propose_trade(
    payload: TradeCreate,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.create_trade(db, current_user, payload)


@router.get("/{trade_id}", response_model=TradeOut, summary="Get trade details and offer history")
def get_trade(
    trade_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.get_trade_detail(db, trade_id, current_user)


@router.post("/{trade_id}/counter", response_model=TradeOut, summary="Submit a counter-offer")
def counter_trade(
    trade_id: UUID,
    payload: TradeCounterOfferIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.counter_offer(db, trade_id, current_user, payload)


@router.post(
    "/{trade_id}/accept",
    response_model=TradeOut,
    summary="Accept current offer and atomically reserve all items",
)
def accept_trade(
    trade_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.accept_trade(db, trade_id, current_user)


@router.post("/{trade_id}/reject", response_model=TradeOut, summary="Decline an incoming trade offer")
def reject_trade(
    trade_id: UUID,
    payload: TradeActionMessageIn | None = None,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.reject_trade(db, trade_id, current_user, payload.reason if payload else "")


@router.post("/{trade_id}/withdraw", response_model=TradeOut, summary="Withdraw an outgoing open offer")
def withdraw_trade(
    trade_id: UUID,
    payload: TradeActionMessageIn | None = None,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.withdraw_trade(db, trade_id, current_user, payload.reason if payload else "")


@router.post(
    "/{trade_id}/cancel",
    response_model=TradeOut,
    summary="Cancel a trade and release any reserved items",
)
def cancel_trade(
    trade_id: UUID,
    payload: TradeActionMessageIn | None = None,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.cancel_trade(db, trade_id, current_user, payload.reason if payload else "")


@router.post(
    "/{trade_id}/complete",
    response_model=TradeOut,
    summary="Confirm handoff completed; completes trade once both sides confirm",
)
def complete_trade(
    trade_id: UUID,
    payload: TradeCompleteIn | None = None,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> TradeOut:
    return trade_service.complete_trade(
        db,
        trade_id,
        current_user,
        meetup_location=payload.meetup_location if payload else None,
        meetup_at=payload.meetup_at if payload else None,
    )
