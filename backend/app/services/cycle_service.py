from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, selectinload

from app.ai.service import build_semantic_fn
from app.matching.cycle_detector import detect_barter_cycles
from app.models.cycle import BarterCycle, BarterCycleParticipant
from app.models.listing import Listing
from app.models.profile import Profile
from app.models.trade import Trade, TradeItem, TradeOffer
from app.models.trust import UserBlock
from app.schemas.cycle import BarterCycleOut
from app.services.matching_service import _to_candidate
from app.services.notification_service import create_notification

CYCLE_EXPIRY_HOURS = 72
OPEN_CYCLE_STATUSES = ("suggested", "pending_approvals")


def _cycle_query():
    return select(BarterCycle).options(
        selectinload(BarterCycle.participants).selectinload(BarterCycleParticipant.user),
        selectinload(BarterCycle.participants)
        .selectinload(BarterCycleParticipant.offered_listing)
        .selectinload(Listing.images),
        selectinload(BarterCycle.participants)
        .selectinload(BarterCycleParticipant.offered_listing)
        .selectinload(Listing.owner),
        selectinload(BarterCycle.participants)
        .selectinload(BarterCycleParticipant.offered_listing)
        .selectinload(Listing.wanted_preferences),
        selectinload(BarterCycle.participants)
        .selectinload(BarterCycleParticipant.receives_listing)
        .selectinload(Listing.images),
        selectinload(BarterCycle.participants)
        .selectinload(BarterCycleParticipant.receives_listing)
        .selectinload(Listing.owner),
        selectinload(BarterCycle.participants)
        .selectinload(BarterCycleParticipant.receives_listing)
        .selectinload(Listing.wanted_preferences),
    )


def _get_cycle_or_404(db: Session, cycle_id: UUID) -> BarterCycle:
    cycle = db.scalar(_cycle_query().where(BarterCycle.id == cycle_id))
    if not cycle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CYCLE_NOT_FOUND", "message": "Barter cycle not found."},
        )
    return cycle


def _require_cycle_participant(cycle: BarterCycle, user: Profile) -> BarterCycleParticipant:
    match = next((p for p in cycle.participants if p.user_id == user.id), None)
    if not match:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "You are not a participant in this barter cycle."},
        )
    return match


def _blocked_pairs(db: Session) -> set[tuple[UUID, UUID]]:
    rows = db.execute(select(UserBlock.blocker_id, UserBlock.blocked_id)).all()
    return {(r[0], r[1]) for r in rows}


def expire_overdue_cycles(db: Session) -> int:
    now = datetime.now(timezone.utc)
    overdue = list(
        db.scalars(
            select(BarterCycle)
            .where(
                BarterCycle.status == "pending_approvals",
                BarterCycle.expires_at.is_not(None),
                BarterCycle.expires_at < now,
            )
            .options(selectinload(BarterCycle.participants))
        ).all()
    )
    for cycle in overdue:
        cycle.status = "expired"
        for p in cycle.participants:
            create_notification(
                db,
                user_id=p.user_id,
                notif_type="cycle_invite",
                title="Barter cycle expired",
                body=f"The {cycle.cycle_length}-person swap cycle did not receive unanimous approval in time.",
                link_url=f"/dashboard/cycles/{cycle.id}",
                metadata={"cycle_id": str(cycle.id), "event": "expired"},
            )
    if overdue:
        db.commit()
    return len(overdue)


def list_cycles_for_user(db: Session, user: Profile) -> list[BarterCycleOut]:
    expire_overdue_cycles(db)
    cycle_ids = list(
        db.scalars(
            select(BarterCycleParticipant.cycle_id).where(BarterCycleParticipant.user_id == user.id)
        ).all()
    )
    if not cycle_ids:
        return []
    cycles = list(
        db.scalars(
            _cycle_query()
            .where(BarterCycle.id.in_(cycle_ids))
            .order_by(desc(BarterCycle.overall_score), desc(BarterCycle.updated_at))
        ).all()
    )
    return [BarterCycleOut.model_validate(c) for c in cycles]


def get_cycle_detail(db: Session, cycle_id: UUID, user: Profile) -> BarterCycleOut:
    expire_overdue_cycles(db)
    cycle = _get_cycle_or_404(db, cycle_id)
    _require_cycle_participant(cycle, user)
    return BarterCycleOut.model_validate(cycle)


def discover_cycles_for_user(db: Session, user: Profile) -> tuple[list[BarterCycleOut], int, int]:
    expired_count = expire_overdue_cycles(db)
    available = list(
        db.scalars(
            select(Listing)
            .where(Listing.status == "available", Listing.reserved_by_trade_id.is_(None))
            .options(
                selectinload(Listing.owner),
                selectinload(Listing.images),
                selectinload(Listing.wanted_preferences),
            )
        ).all()
    )
    by_id = {item.id: item for item in available}
    candidates = [_to_candidate(item) for item in available]
    blocked = _blocked_pairs(db)

    detected = detect_barter_cycles(
        candidates,
        target_owner_id=user.id,
        min_length=3,
        max_length=5,
        blocked_pairs=blocked,
        semantic_fn=build_semantic_fn(),
    )

    new_saved = 0
    for dc in detected:
        exists = db.scalar(
            select(BarterCycle.id).where(BarterCycle.canonical_hash == dc.canonical_hash)
        )
        if exists:
            continue

        cycle = BarterCycle(
            canonical_hash=dc.canonical_hash,
            cycle_length=dc.cycle_length,
            overall_score=dc.overall_score,
            min_edge_score=dc.min_edge_score,
            avg_edge_score=dc.avg_edge_score,
            value_fairness_score=dc.value_fairness_score,
            geo_score=dc.geo_score,
            max_distance_km=dc.max_distance_km,
            status="suggested",
            explanation=dc.explanation,
        )
        db.add(cycle)
        db.flush()

        for hop_idx, edge in enumerate(dc.edges):
            src_listing = by_id[edge.offered_listing_id]
            db.add(
                BarterCycleParticipant(
                    cycle_id=cycle.id,
                    user_id=src_listing.owner_id,
                    offered_listing_id=edge.offered_listing_id,
                    receives_listing_id=edge.receives_listing_id,
                    hop_order=hop_idx,
                    edge_score=edge.edge_score,
                    edge_reason=edge.reason,
                    decision="pending",
                )
            )
        new_saved += 1

    db.commit()
    return list_cycles_for_user(db, user), new_saved, expired_count


def initiate_cycle(db: Session, cycle_id: UUID, user: Profile) -> BarterCycleOut:
    expire_overdue_cycles(db)
    cycle = _get_cycle_or_404(db, cycle_id)
    actor = _require_cycle_participant(cycle, user)

    if cycle.status != "suggested":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": f"Cannot initiate a cycle in '{cycle.status}' state."},
        )

    # Confirm all items are still available before sending invitations
    listing_ids = [p.offered_listing_id for p in cycle.participants]
    items = list(db.scalars(select(Listing).where(Listing.id.in_(listing_ids))).all())
    if len(items) != len(listing_ids) or any(
        i.status != "available" or i.reserved_by_trade_id is not None for i in items
    ):
        cycle.status = "cancelled"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "LISTING_UNAVAILABLE",
                "message": "One or more items in this cycle are no longer available.",
            },
        )

    now = datetime.now(timezone.utc)
    cycle.status = "pending_approvals"
    cycle.expires_at = now + timedelta(hours=CYCLE_EXPIRY_HOURS)
    actor.decision = "accepted"
    actor.responded_at = now

    for p in cycle.participants:
        if p.user_id != user.id:
            create_notification(
                db,
                user_id=p.user_id,
                notif_type="cycle_invite",
                title=f"You're invited to a {cycle.cycle_length}-person swap cycle!",
                body=f"{user.display_name} started a swap cycle involving your item. Approval expires in {CYCLE_EXPIRY_HOURS}h.",
                link_url=f"/dashboard/cycles/{cycle.id}",
                metadata={"cycle_id": str(cycle.id), "event": "invited"},
            )

    db.commit()
    return BarterCycleOut.model_validate(_get_cycle_or_404(db, cycle.id))


def respond_to_cycle(db: Session, cycle_id: UUID, user: Profile, decision: str) -> BarterCycleOut:
    """
    Record an individual participant's accept or reject decision.
    ONLY confirms and atomically reserves listings once ALL participants have accepted!
    """
    expire_overdue_cycles(db)
    try:
        cycle = _get_cycle_or_404(db, cycle_id)
        actor = _require_cycle_participant(cycle, user)

        if cycle.status != "pending_approvals":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "INVALID_STATE", "message": f"Cycle is '{cycle.status}' and cannot accept responses."},
            )

        now = datetime.now(timezone.utc)
        actor.decision = decision
        actor.responded_at = now

        if decision == "rejected":
            cycle.status = "cancelled"
            for p in cycle.participants:
                if p.user_id != user.id:
                    create_notification(
                        db,
                        user_id=p.user_id,
                        notif_type="cycle_invite",
                        title=f"{cycle.cycle_length}-person cycle declined",
                        body=f"{user.display_name} declined the proposed swap cycle. No items were reserved.",
                        link_url=f"/dashboard/cycles/{cycle.id}",
                        metadata={"cycle_id": str(cycle.id), "event": "rejected"},
                    )
            db.commit()
            return BarterCycleOut.model_validate(_get_cycle_or_404(db, cycle.id))

        # Check for unanimous approval
        db.flush()
        all_accepted = all(p.decision == "accepted" for p in cycle.participants)
        if not all_accepted:
            for p in cycle.participants:
                if p.user_id != user.id:
                    create_notification(
                        db,
                        user_id=p.user_id,
                        notif_type="cycle_invite",
                        title=f"{user.display_name} accepted the swap cycle",
                        body="Waiting for remaining participants to approve before reserving items.",
                        link_url=f"/dashboard/cycles/{cycle.id}",
                        metadata={"cycle_id": str(cycle.id), "event": "partial_accept"},
                    )
            db.commit()
            return BarterCycleOut.model_validate(_get_cycle_or_404(db, cycle.id))

        # UNANIMOUS APPROVAL -> atomic deadlock-free reservation
        t_res = db.execute(
            update(BarterCycle)
            .where(BarterCycle.id == cycle.id, BarterCycle.status == "pending_approvals")
            .values(status="confirmed")
        )
        if t_res.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "CYCLE_CONFLICT", "message": "Cycle was updated concurrently. Please refresh."},
            )

        linked_trade = Trade(
            trade_type="cycle",
            cycle_id=cycle.id,
            initiator_id=cycle.participants[0].user_id,
            responder_id=None,
            status="confirmed",
        )
        db.add(linked_trade)
        db.flush()

        listing_ids = sorted(
            {p.offered_listing_id for p in cycle.participants},
            key=lambda u: str(u),
        )
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            db.execute(
                select(Listing.id)
                .where(Listing.id.in_(listing_ids))
                .order_by(Listing.id)
                .with_for_update()
            ).all()

        for lid in listing_ids:
            l_res = db.execute(
                update(Listing)
                .where(
                    Listing.id == lid,
                    Listing.status == "available",
                    Listing.reserved_by_trade_id.is_(None),
                )
                .values(status="reserved", reserved_by_trade_id=linked_trade.id)
            )
            if l_res.rowcount != 1:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "LISTING_ALREADY_RESERVED",
                        "message": "One item in this cycle was just reserved by another trade.",
                    },
                )

        # Populate trade_items for record keeping
        by_listing = {p.offered_listing_id: p for p in cycle.participants}
        for p in cycle.participants:
            receiver = by_listing.get(p.receives_listing_id)
            to_uid = receiver.user_id if receiver else p.user_id
            db.add(
                TradeItem(
                    trade_id=linked_trade.id,
                    listing_id=p.offered_listing_id,
                    from_user_id=p.user_id,
                    to_user_id=to_uid,
                    is_active=True,
                )
            )

        # Auto-cancel competing pending direct trades referencing reserved items
        competing_tids = list(
            db.scalars(
                select(TradeItem.trade_id)
                .join(Trade, Trade.id == TradeItem.trade_id)
                .where(
                    TradeItem.listing_id.in_(listing_ids),
                    TradeItem.is_active.is_(True),
                    TradeItem.trade_id != linked_trade.id,
                    Trade.status.in_(("pending", "negotiating")),
                )
                .distinct()
            ).all()
        )
        for tid in competing_tids:
            t_other = db.get(Trade, tid)
            if t_other:
                t_other.status = "cancelled"
                t_other.current_turn_user_id = None
                db.execute(
                    update(TradeOffer)
                    .where(TradeOffer.trade_id == tid, TradeOffer.status == "open")
                    .values(status="rejected")
                )

        # Auto-cancel competing pending cycles referencing reserved items
        competing_cids = list(
            db.scalars(
                select(BarterCycleParticipant.cycle_id)
                .join(BarterCycle, BarterCycle.id == BarterCycleParticipant.cycle_id)
                .where(
                    BarterCycleParticipant.offered_listing_id.in_(listing_ids),
                    BarterCycleParticipant.cycle_id != cycle.id,
                    BarterCycle.status.in_(OPEN_CYCLE_STATUSES),
                )
                .distinct()
            ).all()
        )
        for cid in competing_cids:
            c_other = db.get(BarterCycle, cid)
            if c_other:
                c_other.status = "cancelled"

        for p in cycle.participants:
            create_notification(
                db,
                user_id=p.user_id,
                notif_type="cycle_invite",
                title=f"Unanimous approval! {cycle.cycle_length}-person cycle confirmed",
                body="All items are now reserved. Coordinate your public meetup handoffs.",
                link_url=f"/dashboard/cycles/{cycle.id}",
                metadata={"cycle_id": str(cycle.id), "event": "confirmed"},
            )

        db.commit()
    except (OperationalError, IntegrityError) as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "CONCURRENCY_CONFLICT",
                "message": "Another swap modified these items concurrently. Please retry.",
            },
        ) from exc

    return BarterCycleOut.model_validate(_get_cycle_or_404(db, cycle_id))


def confirm_cycle_handoff(db: Session, cycle_id: UUID, user: Profile) -> BarterCycleOut:
    cycle = _get_cycle_or_404(db, cycle_id)
    actor = _require_cycle_participant(cycle, user)

    if cycle.status != "confirmed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": "Only confirmed cycles can confirm handoff."},
        )

    actor.handoff_confirmed = True
    db.flush()

    if all(p.handoff_confirmed for p in cycle.participants):
        cycle.status = "completed"
        linked_trade = db.scalar(select(Trade).where(Trade.cycle_id == cycle.id))
        if linked_trade:
            linked_trade.status = "completed"
            db.execute(
                update(Listing)
                .where(Listing.reserved_by_trade_id == linked_trade.id)
                .values(status="traded", reserved_by_trade_id=None)
            )
        for p in cycle.participants:
            db.execute(
                update(Profile)
                .where(Profile.id == p.user_id)
                .values(completed_trades_count=Profile.completed_trades_count + 1)
            )
            create_notification(
                db,
                user_id=p.user_id,
                notif_type="cycle_invite",
                title=f"{cycle.cycle_length}-person swap cycle completed!",
                body="Everyone confirmed handoff. All items have been marked as traded.",
                link_url=f"/dashboard/cycles/{cycle.id}",
                metadata={"cycle_id": str(cycle.id), "event": "completed"},
            )

    db.commit()
    return BarterCycleOut.model_validate(_get_cycle_or_404(db, cycle.id))


def cancel_cycle(db: Session, cycle_id: UUID, user: Profile) -> BarterCycleOut:
    cycle = _get_cycle_or_404(db, cycle_id)
    _require_cycle_participant(cycle, user)

    if cycle.status in ("completed", "cancelled", "expired"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "INVALID_STATE", "message": f"Cycle is already '{cycle.status}'."},
        )

    was_confirmed = cycle.status == "confirmed"
    cycle.status = "cancelled"
    if was_confirmed:
        linked_trade = db.scalar(select(Trade).where(Trade.cycle_id == cycle.id))
        if linked_trade:
            linked_trade.status = "cancelled"
            db.execute(
                update(Listing)
                .where(Listing.reserved_by_trade_id == linked_trade.id)
                .values(status="available", reserved_by_trade_id=None)
            )

    for p in cycle.participants:
        if p.user_id != user.id:
            create_notification(
                db,
                user_id=p.user_id,
                notif_type="cycle_invite",
                title=f"{cycle.cycle_length}-person cycle cancelled",
                body=f"{user.display_name} cancelled the cycle. Any reserved items were released.",
                link_url=f"/dashboard/cycles/{cycle.id}",
                metadata={"cycle_id": str(cycle.id), "event": "cancelled"},
            )

    db.commit()
    return BarterCycleOut.model_validate(_get_cycle_or_404(db, cycle.id))
