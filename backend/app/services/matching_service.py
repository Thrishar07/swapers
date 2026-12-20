from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.ai.service import build_semantic_fn
from app.matching.direct_matcher import (
    ListingCandidate,
    WantCandidate,
    find_direct_matches_for_owner,
)
from app.models.listing import Listing
from app.models.match import DirectMatch
from app.models.notification import Notification
from app.models.profile import Profile
from app.models.trust import UserBlock
from app.schemas.listing import ListingOut
from app.schemas.match import DirectMatchOut
from app.services.notification_service import create_notification


def _to_candidate(listing: Listing) -> ListingCandidate:
    return ListingCandidate(
        id=listing.id,
        owner_id=listing.owner_id,
        title=listing.title,
        description=listing.description,
        category=listing.category,
        condition=listing.condition,
        city=listing.city,
        approx_value=float(listing.approx_value) if listing.approx_value is not None else None,
        latitude=listing.latitude,
        longitude=listing.longitude,
        search_radius_km=listing.search_radius_km,
        tags=tuple(listing.tags or []),
        wants=tuple(
            WantCandidate(
                desired_title=w.desired_title,
                desired_category=w.desired_category,
                desired_description=w.desired_description or "",
                min_condition=w.min_condition,
                approx_value_min=float(w.approx_value_min) if w.approx_value_min is not None else None,
                approx_value_max=float(w.approx_value_max) if w.approx_value_max is not None else None,
            )
            for w in listing.wanted_preferences
        ),
    )


def _load_match_dtos(db: Session, rows: list[DirectMatch]) -> list[DirectMatchOut]:
    results: list[DirectMatchOut] = []
    for row in rows:
        if (
            not row.source_listing
            or not row.target_listing
            or row.source_listing.status != "available"
            or row.target_listing.status != "available"
        ):
            continue
        results.append(
            DirectMatchOut(
                id=row.id,
                source_listing_id=row.source_listing_id,
                target_listing_id=row.target_listing_id,
                forward_score=row.forward_score,
                reverse_score=row.reverse_score,
                mutual_score=row.mutual_score,
                explanation=row.explanation or {},
                computed_at=row.computed_at,
                source_listing=ListingOut.model_validate(row.source_listing),
                target_listing=ListingOut.model_validate(row.target_listing),
            )
        )
    return results


def _match_select(listing_ids: list[UUID]):
    return (
        select(DirectMatch)
        .where(DirectMatch.source_listing_id.in_(listing_ids))
        .options(
            selectinload(DirectMatch.source_listing).selectinload(Listing.owner),
            selectinload(DirectMatch.source_listing).selectinload(Listing.images),
            selectinload(DirectMatch.source_listing).selectinload(Listing.wanted_preferences),
            selectinload(DirectMatch.target_listing).selectinload(Listing.owner),
            selectinload(DirectMatch.target_listing).selectinload(Listing.images),
            selectinload(DirectMatch.target_listing).selectinload(Listing.wanted_preferences),
        )
        .order_by(desc(DirectMatch.mutual_score), desc(DirectMatch.computed_at))
    )


def recompute_direct_matches(db: Session, user: Profile, *, notify_threshold: float = 0.65) -> tuple[list[DirectMatchOut], int]:
    available_listings = list(
        db.scalars(
            select(Listing)
            .where(Listing.status == "available")
            .options(
                selectinload(Listing.owner),
                selectinload(Listing.images),
                selectinload(Listing.wanted_preferences),
            )
        ).all()
    )
    by_id = {item.id: item for item in available_listings}
    my_listing_ids = [item.id for item in available_listings if item.owner_id == user.id]

    if not my_listing_ids:
        return [], 0

    blocked_rows = db.execute(
        select(UserBlock.blocker_id, UserBlock.blocked_id).where(
            (UserBlock.blocker_id == user.id) | (UserBlock.blocked_id == user.id)
        )
    ).all()
    blocked_ids = {r[1] if r[0] == user.id else r[0] for r in blocked_rows}
    candidates = [
        _to_candidate(item) for item in available_listings if item.owner_id not in blocked_ids
    ]
    matches = find_direct_matches_for_owner(
        user.id, candidates, semantic_fn=build_semantic_fn()
    )

    existing_rows = list(
        db.scalars(
            select(DirectMatch).where(DirectMatch.source_listing_id.in_(my_listing_ids))
        ).all()
    )
    existing_by_pair = {
        (row.source_listing_id, row.target_listing_id): row for row in existing_rows
    }

    now = datetime.now(timezone.utc)
    seen_pairs: set[tuple[UUID, UUID]] = set()
    notifications_created = 0

    for res in matches:
        pair = (res.source_listing_id, res.target_listing_id)
        seen_pairs.add(pair)
        existing = existing_by_pair.get(pair)
        if existing:
            existing.forward_score = res.forward.score
            existing.reverse_score = res.reverse.score
            existing.mutual_score = res.mutual_score
            existing.explanation = res.explanation
            existing.computed_at = now
        else:
            db.add(
                DirectMatch(
                    source_listing_id=res.source_listing_id,
                    target_listing_id=res.target_listing_id,
                    forward_score=res.forward.score,
                    reverse_score=res.reverse.score,
                    mutual_score=res.mutual_score,
                    explanation=res.explanation,
                    computed_at=now,
                )
            )
            if res.mutual_score >= notify_threshold:
                src = by_id.get(res.source_listing_id)
                tgt = by_id.get(res.target_listing_id)
                if src and tgt:
                    pct = round(res.mutual_score * 100)
                    # Avoid duplicate notifications for the exact same match pair
                    already_notified = db.scalar(
                        select(Notification.id).where(
                            Notification.user_id == user.id,
                            Notification.type == "match",
                            Notification.link_url == "/dashboard/matches",
                            Notification.title == f"{pct}% mutual match found",
                        )
                    )
                    if not already_notified:
                        create_notification(
                            db,
                            user_id=user.id,
                            notif_type="match",
                            title=f"{pct}% mutual match found",
                            body=f"Your '{src.title}' matches '{tgt.title}' in {tgt.city}.",
                            link_url="/dashboard/matches",
                            metadata={
                                "source_listing_id": str(src.id),
                                "target_listing_id": str(tgt.id),
                                "mutual_score": res.mutual_score,
                            },
                        )
                        notifications_created += 1

    # Remove stale matches involving user's listings that no longer qualify
    for pair, old_row in existing_by_pair.items():
        if pair not in seen_pairs:
            db.delete(old_row)

    db.commit()

    refreshed = list(db.scalars(_match_select(my_listing_ids)).all())
    return _load_match_dtos(db, refreshed), notifications_created


def get_direct_matches_for_user(db: Session, user: Profile, *, auto_compute: bool = True) -> list[DirectMatchOut]:
    my_listing_ids = list(
        db.scalars(
            select(Listing.id).where(Listing.owner_id == user.id, Listing.status == "available")
        ).all()
    )
    if not my_listing_ids:
        return []

    rows = list(db.scalars(_match_select(my_listing_ids)).all())
    dtos = _load_match_dtos(db, rows)
    if not dtos and auto_compute:
        dtos, _ = recompute_direct_matches(db, user)
    return dtos
