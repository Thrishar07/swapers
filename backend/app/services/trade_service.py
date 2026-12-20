from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, selectinload

from app.models.listing import Listing
from app.models.profile import Profile
from app.models.trade import Trade, TradeItem, TradeOffer
from app.schemas.trade import TradeCounterOfferIn, TradeCreate, TradeOut
from app.services.notification_service import create_notification

OPEN_TRADE_STATUSES = ("pending", "negotiating")
TRADE_EXPIRY_HOURS = 72


def _trade_query():
    return select(Trade).options(
        selectinload(Trade.initiator),
        selectinload(Trade.responder),
        selectinload(Trade.items).selectinload(TradeItem.listing).selectinload(Listing.images),
        selectinload(Trade.items).selectinload(TradeItem.listing).selectinload(Listing.owner),
        selectinload(Trade.items).selectinload(TradeItem.listing).selectinload(Listing.wanted_preferences),
        selectinload(Trade.offers).selectinload(TradeOffer.proposed_by),
    )


def _get_trade_or_404(db: Session, trade_id: UUID) -> Trade:
    trade = db.scalar(_trade_query().where(Trade.id == trade_id))
    if not trade:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TRADE_NOT_FOUND", "message": "Trade not found."},
        )
    return trade


def _require_participant(trade: Trade, user: Profile) -> None:
    if user.id not in (trade.initiator_id, trade.responder_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "You are not a participant in this trade."},
        )


def _counterparty_id(trade: Trade, user_id: UUID) -> UUID:
    assert trade.responder_id is not None
    return trade.responder_id if user_id == trade.initiator_id else trade.initiator_id


def _load_and_validate_items(
    db: Session,
    offered_ids: list[UUID],
    requested_ids: list[UUID],
    proposer: Profile,
    expected_counterparty_id: UUID | None = None,
) -> tuple[list[Listing], list[Listing], UUID]:
    uniq_offered = list(dict.fromkeys(offered_ids))
    uniq_requested = list(dict.fromkeys(requested_ids))

    if set(uniq_offered) & set(uniq_requested):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_TRADE_ITEMS",
                "message": "The same item cannot be both offered and requested.",
            },
        )

    all_ids = uniq_offered + uniq_requested
    listings = list(
        db.scalars(select(Listing).where(Listing.id.in_(all_ids))).all()
    )
    by_id = {item.id: item for item in listings}

    if len(by_id) != len(all_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "LISTING_NOT_FOUND", "message": "One or more selected listings do not exist."},
        )

    offered = [by_id[lid] for lid in uniq_offered]
    requested = [by_id[lid] for lid in uniq_requested]

    for item in offered:
        if item.owner_id != proposer.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "NOT_OWNER", "message": "You can only offer your own listings."},
            )
        if item.status != "available" or item.reserved_by_trade_id is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "LISTING_UNAVAILABLE",
                    "message": f"'{item.title}' is no longer available for barter.",
                },
            )

    counterparty_owners = {item.owner_id for item in requested}
    if len(counterparty_owners) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "MULTIPLE_OWNERS",
                "message": "All requested items in a direct swap must belong to the same user.",
            },
        )
    counterparty_id = next(iter(counterparty_owners))
    if counterparty_id == proposer.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "SELF_TRADE", "message": "You cannot propose a trade with yourself."},
        )
    if expected_counterparty_id and counterparty_id != expected_counterparty_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_COUNTERPARTY",
                "message": "Counter-offer items must belong to the same trade partner.",
            },
        )

    for item in requested:
        if item.status != "available" or item.reserved_by_trade_id is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "LISTING_UNAVAILABLE",
                    "message": f"'{item.title}' is no longer available for barter.",
                },
            )

    return offered, requested, counterparty_id


def _offer_snapshot(
    offered: list[Listing],
    requested: list[Listing],
    proposer_id: UUID,
    meetup_location: str | None = None,
    meetup_at: datetime | None = None,
) -> dict:
    return {
        "proposed_by_id": str(proposer_id),
        "offered": [{"id": str(l.id), "title": l.title, "city": l.city} for l in offered],
        "requested": [{"id": str(l.id), "title": l.title, "city": l.city} for l in requested],
        "meetup_location": meetup_location,
        "meetup_at": meetup_at.isoformat() if meetup_at else None,
    }


def _check_duplicate_open_trade(
    db: Session,
    user_a: UUID,
    user_b: UUID,
    listing_ids_set: set[UUID],
) -> None:
    open_trades = list(
        db.scalars(
            select(Trade)
            .where(
                Trade.trade_type == "direct",
                Trade.status.in_(OPEN_TRADE_STATUSES),
                or_(
                    (Trade.initiator_id == user_a) & (Trade.responder_id == user_b),
                    (Trade.initiator_id == user_b) & (Trade.responder_id == user_a),
                ),
            )
            .options(selectinload(Trade.items))
        ).all()
    )
    for t in open_trades:
        active_ids = {item.listing_id for item in t.items if item.is_active}
        if active_ids == listing_ids_set:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "DUPLICATE_TRADE",
                    "message": "An active trade proposal already exists for these exact items.",
                },
            )


def create_trade(db: Session, initiator: Profile, payload: TradeCreate) -> TradeOut:
    offered, requested, responder_id = _load_and_validate_items(
        db, payload.offered_listing_ids, payload.requested_listing_ids, initiator
    )
    all_ids_set = {item.id for item in offered + requested}
    _check_duplicate_open_trade(db, initiator.id, responder_id, all_ids_set)

    expires_at = datetime.now(timezone.utc) + timedelta(hours=TRADE_EXPIRY_HOURS)
    trade = Trade(
        trade_type="direct",
        initiator_id=initiator.id,
        responder_id=responder_id,
        status="pending",
        current_turn_user_id=responder_id,
        meetup_location=payload.meetup_location.strip() if payload.meetup_location else None,
        meetup_at=payload.meetup_at,
        expires_at=expires_at,
    )
    db.add(trade)
    db.flush()

    for item in offered:
        db.add(
            TradeItem(
                trade_id=trade.id,
                listing_id=item.id,
                from_user_id=initiator.id,
                to_user_id=responder_id,
                is_active=True,
            )
        )
    for item in requested:
        db.add(
            TradeItem(
                trade_id=trade.id,
                listing_id=item.id,
                from_user_id=responder_id,
                to_user_id=initiator.id,
                is_active=True,
            )
        )

    db.add(
        TradeOffer(
            trade_id=trade.id,
            proposed_by_id=initiator.id,
            snapshot=_offer_snapshot(
                offered, requested, initiator.id, trade.meetup_location, trade.meetup_at
            ),
            message=payload.message.strip(),
            status="open",
        )
    )

    create_notification(
        db,
        user_id=responder_id,
        notif_type="trade_update",
        title=f"New swap proposal from {initiator.display_name}",
        body=f"Offers {', '.join(l.title for l in offered)} for {', '.join(l.title for l in requested)}.",
        link_url=f"/dashboard/trades/{trade.id}",
        metadata={"trade_id": str(trade.id), "event": "proposed"},
    )

    db.commit()
    return TradeOut.model_validate(_get_trade_or_404(db, trade.id))


def list_trades(
    db: Session,
    user: Profile,
    *,
    role: str | None = None,
    status_filter: str | None = None,
) -> list[TradeOut]:
    stmt = _trade_query().where(Trade.trade_type == "direct")
    if role == "incoming":
        stmt = stmt.where(Trade.responder_id == user.id)
    elif role == "outgoing":
        stmt = stmt.where(Trade.initiator_id == user.id)
    else:
        stmt = stmt.where(or_(Trade.initiator_id == user.id, Trade.responder_id == user.id))

    if status_filter:
        stmt = stmt.where(Trade.status == status_filter)

    stmt = stmt.order_by(desc(Trade.updated_at))
    trades = list(db.scalars(stmt).all())
    return [TradeOut.model_validate(t) for t in trades]


def get_trade_detail(db: Session, trade_id: UUID, user: Profile) -> TradeOut:
    trade = _get_trade_or_404(db, trade_id)
    _require_participant(trade, user)
    return TradeOut.model_validate(trade)


def counter_offer(
    db: Session, trade_id: UUID, user: Profile, payload: TradeCounterOfferIn
) -> TradeOut:
    trade = _get_trade_or_404(db, trade_id)
    _require_participant(trade, user)

    if trade.status not in OPEN_TRADE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATE",
                "message": f"Cannot counter-offer a trade in '{trade.status}' state.",
            },
        )
    if trade.current_turn_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "NOT_YOUR_TURN",
                "message": "Wait for the other participant to respond before countering again.",
            },
        )

    other_id = _counterparty_id(trade, user.id)
    offered, requested, _ = _load_and_validate_items(
        db,
        payload.offered_listing_ids,
        payload.requested_listing_ids,
        user,
        expected_counterparty_id=other_id,
    )

    # Supersede previous open offer and deactivate previous active item links
    for offer in trade.offers:
        if offer.status == "open":
            offer.status = "superseded"
    for item in trade.items:
        item.is_active = False
    db.flush()

    for listing in offered:
        db.add(
            TradeItem(
                trade_id=trade.id,
                listing_id=listing.id,
                from_user_id=user.id,
                to_user_id=other_id,
                is_active=True,
            )
        )
    for listing in requested:
        db.add(
            TradeItem(
                trade_id=trade.id,
                listing_id=listing.id,
                from_user_id=other_id,
                to_user_id=user.id,
                is_active=True,
            )
        )

    if payload.meetup_location is not None:
        trade.meetup_location = payload.meetup_location.strip() or None
    if payload.meetup_at is not None:
        trade.meetup_at = payload.meetup_at

    trade.status = "negotiating"
    trade.current_turn_user_id = other_id
    trade.expires_at = datetime.now(timezone.utc) + timedelta(hours=TRADE_EXPIRY_HOURS)

    db.add(
        TradeOffer(
            trade_id=trade.id,
            proposed_by_id=user.id,
            snapshot=_offer_snapshot(
                offered, requested, user.id, trade.meetup_location, trade.meetup_at
            ),
            message=payload.message.strip(),
            status="open",
        )
    )

    create_notification(
        db,
        user_id=other_id,
        notif_type="trade_update",
        title=f"Counter-offer from {user.display_name}",
        body=payload.message.strip() or f"Updated swap terms: {', '.join(l.title for l in offered)} ↔ {', '.join(l.title for l in requested)}.",
        link_url=f"/dashboard/trades/{trade.id}",
        metadata={"trade_id": str(trade.id), "event": "countered"},
    )

    db.commit()
    return TradeOut.model_validate(_get_trade_or_404(db, trade.id))


def accept_trade(db: Session, trade_id: UUID, user: Profile) -> TradeOut:
    """
    Atomically confirm a trade and reserve all active listings.
    - PostgreSQL: deadlock-free sorted SELECT ... FOR UPDATE + conditional UPDATE.
    - SQLite / portable: conditional atomic UPDATE checking status='available'
      AND reserved_by_trade_id IS NULL inside one transaction, rejecting races with 409.
    """
    try:
        trade = _get_trade_or_404(db, trade_id)
        _require_participant(trade, user)

        if trade.status not in OPEN_TRADE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "INVALID_STATE",
                    "message": f"This trade cannot be accepted because its status is '{trade.status}'.",
                },
            )
        if trade.current_turn_user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "NOT_YOUR_TURN",
                    "message": "Only the recipient of the latest offer can accept it.",
                },
            )

        active_listing_ids = sorted(
            {item.listing_id for item in trade.items if item.is_active},
            key=lambda u: str(u),
        )
        if not active_listing_ids:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "EMPTY_TRADE", "message": "Trade has no active items."},
            )

        # Conditional atomic transition on the trade itself first
        t_res = db.execute(
            update(Trade)
            .where(
                Trade.id == trade.id,
                Trade.status.in_(OPEN_TRADE_STATUSES),
                Trade.current_turn_user_id == user.id,
            )
            .values(status="confirmed", current_turn_user_id=None)
        )
        if t_res.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "TRADE_CONFLICT", "message": "Trade was modified concurrently. Please refresh."},
            )

        # On PostgreSQL, acquire deterministic sorted row locks to eliminate deadlocks
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            db.execute(
                select(Listing.id)
                .where(Listing.id.in_(active_listing_ids))
                .order_by(Listing.id)
                .with_for_update()
            ).all()

        # Conditional atomic reservation on every listing (sorted order)
        for lid in active_listing_ids:
            l_res = db.execute(
                update(Listing)
                .where(
                    Listing.id == lid,
                    Listing.status == "available",
                    Listing.reserved_by_trade_id.is_(None),
                )
                .values(status="reserved", reserved_by_trade_id=trade.id)
            )
            if l_res.rowcount != 1:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "LISTING_ALREADY_RESERVED",
                        "message": "One of the items in this trade was just reserved by another exchange.",
                    },
                )

        # Mark current open offer accepted
        db.execute(
            update(TradeOffer)
            .where(TradeOffer.trade_id == trade.id, TradeOffer.status == "open")
            .values(status="accepted")
        )

        # Auto-cancel competing pending/negotiating trades involving any of these listings
        competing_trade_ids = list(
            db.scalars(
                select(TradeItem.trade_id)
                .join(Trade, Trade.id == TradeItem.trade_id)
                .where(
                    TradeItem.listing_id.in_(active_listing_ids),
                    TradeItem.is_active.is_(True),
                    TradeItem.trade_id != trade.id,
                    Trade.status.in_(OPEN_TRADE_STATUSES),
                )
                .distinct()
            ).all()
        )
        for other_tid in competing_trade_ids:
            other_trade = db.get(Trade, other_tid)
            if not other_trade:
                continue
            other_trade.status = "cancelled"
            other_trade.current_turn_user_id = None
            db.execute(
                update(TradeOffer)
                .where(TradeOffer.trade_id == other_tid, TradeOffer.status == "open")
                .values(status="rejected")
            )
            for participant_id in (other_trade.initiator_id, other_trade.responder_id):
                if participant_id:
                    create_notification(
                        db,
                        user_id=participant_id,
                        notif_type="trade_update",
                        title="Trade cancelled — item reserved",
                        body="An item in this proposal was confirmed in another swap.",
                        link_url=f"/dashboard/trades/{other_tid}",
                        metadata={"trade_id": str(other_tid), "event": "auto_cancelled"},
                    )

        other_id = _counterparty_id(trade, user.id)
        create_notification(
            db,
            user_id=other_id,
            notif_type="trade_update",
            title=f"{user.display_name} accepted your swap!",
            body="All items are now reserved. Arrange a safe public meetup to complete the exchange.",
            link_url=f"/dashboard/trades/{trade.id}",
            metadata={"trade_id": str(trade.id), "event": "confirmed"},
        )

        db.commit()
    except (OperationalError, IntegrityError) as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "CONCURRENCY_CONFLICT",
                "message": "Another swap modified these items at the same time. Please retry.",
            },
        ) from exc

    return TradeOut.model_validate(_get_trade_or_404(db, trade_id))


def reject_trade(db: Session, trade_id: UUID, user: Profile, reason: str = "") -> TradeOut:
    trade = _get_trade_or_404(db, trade_id)
    _require_participant(trade, user)

    if trade.status not in OPEN_TRADE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": f"Cannot reject a trade in '{trade.status}' state."},
        )
    if trade.current_turn_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "NOT_YOUR_TURN", "message": "Only the recipient of the latest offer can reject it."},
        )

    trade.status = "cancelled"
    trade.current_turn_user_id = None
    db.execute(
        update(TradeOffer)
        .where(TradeOffer.trade_id == trade.id, TradeOffer.status == "open")
        .values(status="rejected")
    )
    other_id = _counterparty_id(trade, user.id)
    create_notification(
        db,
        user_id=other_id,
        notif_type="trade_update",
        title=f"{user.display_name} declined the swap",
        body=reason.strip() or "The trade proposal was declined.",
        link_url=f"/dashboard/trades/{trade.id}",
        metadata={"trade_id": str(trade.id), "event": "rejected"},
    )
    db.commit()
    return TradeOut.model_validate(_get_trade_or_404(db, trade.id))


def withdraw_trade(db: Session, trade_id: UUID, user: Profile, reason: str = "") -> TradeOut:
    trade = _get_trade_or_404(db, trade_id)
    _require_participant(trade, user)

    if trade.status not in OPEN_TRADE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": f"Cannot withdraw a trade in '{trade.status}' state."},
        )
    # Only the sender of the current open offer (i.e. NOT current_turn_user_id) can withdraw it
    if trade.current_turn_user_id == user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CANNOT_WITHDRAW", "message": "Use reject to decline an offer sent to you."},
        )

    trade.status = "cancelled"
    trade.current_turn_user_id = None
    db.execute(
        update(TradeOffer)
        .where(TradeOffer.trade_id == trade.id, TradeOffer.status == "open")
        .values(status="rejected")
    )
    other_id = _counterparty_id(trade, user.id)
    create_notification(
        db,
        user_id=other_id,
        notif_type="trade_update",
        title=f"{user.display_name} withdrew the proposal",
        body=reason.strip() or "The open swap request was withdrawn.",
        link_url=f"/dashboard/trades/{trade.id}",
        metadata={"trade_id": str(trade.id), "event": "withdrawn"},
    )
    db.commit()
    return TradeOut.model_validate(_get_trade_or_404(db, trade.id))


def cancel_trade(db: Session, trade_id: UUID, user: Profile, reason: str = "") -> TradeOut:
    trade = _get_trade_or_404(db, trade_id)
    _require_participant(trade, user)

    if trade.status in ("completed", "cancelled", "expired"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": f"Trade is already '{trade.status}'."},
        )

    was_confirmed = trade.status == "confirmed"
    trade.status = "cancelled"
    trade.current_turn_user_id = None

    db.execute(
        update(TradeOffer)
        .where(TradeOffer.trade_id == trade.id, TradeOffer.status == "open")
        .values(status="rejected")
    )

    if was_confirmed:
        # Release ONLY listings reserved by this specific trade
        db.execute(
            update(Listing)
            .where(Listing.reserved_by_trade_id == trade.id)
            .values(status="available", reserved_by_trade_id=None)
        )

    other_id = _counterparty_id(trade, user.id)
    create_notification(
        db,
        user_id=other_id,
        notif_type="trade_update",
        title=f"Trade cancelled by {user.display_name}",
        body=reason.strip()
        or ("Reserved items have been released back to the marketplace." if was_confirmed else "The trade was cancelled."),
        link_url=f"/dashboard/trades/{trade.id}",
        metadata={"trade_id": str(trade.id), "event": "cancelled"},
    )
    db.commit()
    return TradeOut.model_validate(_get_trade_or_404(db, trade.id))


def complete_trade(
    db: Session,
    trade_id: UUID,
    user: Profile,
    *,
    meetup_location: str | None = None,
    meetup_at: datetime | None = None,
) -> TradeOut:
    trade = _get_trade_or_404(db, trade_id)
    _require_participant(trade, user)

    if trade.status != "confirmed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "INVALID_STATE",
                "message": "Only confirmed trades can be marked as completed.",
            },
        )

    if meetup_location is not None:
        trade.meetup_location = meetup_location.strip() or None
    if meetup_at is not None:
        trade.meetup_at = meetup_at

    if user.id == trade.initiator_id:
        trade.initiator_confirmed_handoff = True
    else:
        trade.responder_confirmed_handoff = True

    other_id = _counterparty_id(trade, user.id)

    if trade.initiator_confirmed_handoff and trade.responder_confirmed_handoff:
        trade.status = "completed"
        db.execute(
            update(Listing)
            .where(Listing.reserved_by_trade_id == trade.id)
            .values(status="traded", reserved_by_trade_id=None)
        )
        # Increment completed_trades_count for both participants
        for pid in (trade.initiator_id, trade.responder_id):
            if pid:
                db.execute(
                    update(Profile)
                    .where(Profile.id == pid)
                    .values(completed_trades_count=Profile.completed_trades_count + 1)
                )
        for pid in (trade.initiator_id, trade.responder_id):
            if pid:
                create_notification(
                    db,
                    user_id=pid,
                    notif_type="trade_update",
                    title="Swap completed!",
                    body="Both participants confirmed the handoff. Your items have been marked as traded.",
                    link_url=f"/dashboard/trades/{trade.id}",
                    metadata={"trade_id": str(trade.id), "event": "completed"},
                )
    else:
        create_notification(
            db,
            user_id=other_id,
            notif_type="trade_update",
            title=f"{user.display_name} confirmed handoff",
            body="Confirm once you have inspected and received your item to complete the swap.",
            link_url=f"/dashboard/trades/{trade.id}",
            metadata={"trade_id": str(trade.id), "event": "handoff_partial"},
        )

    db.commit()
    return TradeOut.model_validate(_get_trade_or_404(db, trade.id))
