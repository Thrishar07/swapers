from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.listing import Listing, ListingImage, SavedListing, WantedPreference
from app.models.profile import Profile
from app.schemas.listing import (
    ListingCreate,
    ListingImageIn,
    ListingOut,
    ListingUpdate,
    WantedPreferenceIn,
)


def _listing_query():
    return select(Listing).options(
        selectinload(Listing.owner),
        selectinload(Listing.images),
        selectinload(Listing.wanted_preferences),
    )


def _attach_saved_flags(db: Session, listings: list[Listing], current_user: Profile | None) -> list[ListingOut]:
    saved_ids: set[UUID] = set()
    if current_user and listings:
        listing_ids = [item.id for item in listings]
        rows = db.scalars(
            select(SavedListing.listing_id).where(
                SavedListing.user_id == current_user.id,
                SavedListing.listing_id.in_(listing_ids),
            )
        ).all()
        saved_ids = set(rows)

    results: list[ListingOut] = []
    for item in listings:
        dto = ListingOut.model_validate(item)
        dto.is_saved = item.id in saved_ids
        results.append(dto)
    return results


def browse_listings(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    condition: str | None = None,
    city: str | None = None,
    min_value: float | None = None,
    max_value: float | None = None,
    sort: str = "newest",
    limit: int = 20,
    offset: int = 0,
    current_user: Profile | None = None,
) -> tuple[list[ListingOut], int]:
    stmt = _listing_query().where(Listing.status == "available")

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Listing.title.ilike(pattern),
                Listing.description.ilike(pattern),
                Listing.city.ilike(pattern),
            )
        )
    if category:
        stmt = stmt.where(Listing.category == category)
    if condition:
        stmt = stmt.where(Listing.condition == condition)
    if city and city.strip():
        stmt = stmt.where(func.lower(Listing.city).like(f"%{city.strip().lower()}%"))
    if min_value is not None:
        stmt = stmt.where(Listing.approx_value >= min_value)
    if max_value is not None:
        stmt = stmt.where(Listing.approx_value <= max_value)

    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.scalar(count_stmt) or 0)

    if sort == "value_asc":
        stmt = stmt.order_by(asc(Listing.approx_value).nulls_last(), desc(Listing.created_at))
    elif sort == "value_desc":
        stmt = stmt.order_by(desc(Listing.approx_value).nulls_last(), desc(Listing.created_at))
    else:
        stmt = stmt.order_by(desc(Listing.created_at))

    items = list(db.scalars(stmt.offset(offset).limit(limit)).all())
    return _attach_saved_flags(db, items, current_user), total


def get_listing_or_404(db: Session, listing_id: UUID, current_user: Profile | None = None) -> ListingOut:
    listing = db.scalar(_listing_query().where(Listing.id == listing_id))
    if not listing or listing.status == "removed":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "LISTING_NOT_FOUND", "message": "Listing not found."},
        )
    if listing.status != "available" and (not current_user or listing.owner_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "LISTING_NOT_FOUND", "message": "Listing is not currently available."},
        )
    return _attach_saved_flags(db, [listing], current_user)[0]


def get_my_listings(db: Session, owner: Profile, status_filter: str | None = None) -> list[ListingOut]:
    stmt = _listing_query().where(Listing.owner_id == owner.id, Listing.status != "removed")
    if status_filter:
        stmt = stmt.where(Listing.status == status_filter)
    stmt = stmt.order_by(desc(Listing.created_at))
    items = list(db.scalars(stmt).all())
    return _attach_saved_flags(db, items, owner)


def get_user_public_listings(db: Session, user_id: UUID, current_user: Profile | None = None) -> list[ListingOut]:
    stmt = (
        _listing_query()
        .where(Listing.owner_id == user_id, Listing.status == "available")
        .order_by(desc(Listing.created_at))
    )
    items = list(db.scalars(stmt).all())
    return _attach_saved_flags(db, items, current_user)


def create_listing(db: Session, owner: Profile, payload: ListingCreate) -> ListingOut:
    cleaned_tags = [tag.strip().lower()[:32] for tag in payload.tags if tag.strip()]
    listing = Listing(
        owner_id=owner.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        condition=payload.condition,
        approx_value=payload.approx_value,
        currency=payload.currency.upper(),
        city=payload.city.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        search_radius_km=payload.search_radius_km,
        tags=list(dict.fromkeys(cleaned_tags)),
    )
    db.add(listing)
    db.flush()

    has_primary = False
    for idx, img in enumerate(payload.images):
        is_primary = img.is_primary and not has_primary
        if is_primary:
            has_primary = True
        db.add(
            ListingImage(
                listing_id=listing.id,
                storage_path=img.storage_path,
                public_url=img.public_url,
                sort_order=idx,
                is_primary=is_primary,
            )
        )
    if payload.images and not has_primary:
        first_img = db.scalar(
            select(ListingImage)
            .where(ListingImage.listing_id == listing.id)
            .order_by(asc(ListingImage.sort_order))
        )
        if first_img:
            first_img.is_primary = True

    for want in payload.wanted_preferences:
        db.add(
            WantedPreference(
                listing_id=listing.id,
                desired_title=want.desired_title.strip(),
                desired_category=want.desired_category,
                desired_description=want.desired_description.strip(),
                min_condition=want.min_condition,
                approx_value_min=want.approx_value_min,
                approx_value_max=want.approx_value_max,
            )
        )

    db.commit()
    return get_listing_or_404(db, listing.id, current_user=owner)


def _require_owner_listing(db: Session, listing_id: UUID, owner: Profile) -> Listing:
    listing = db.scalar(_listing_query().where(Listing.id == listing_id))
    if not listing or listing.status == "removed":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "LISTING_NOT_FOUND", "message": "Listing not found."},
        )
    if listing.owner_id != owner.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "You can only modify your own listings."},
        )
    return listing


def update_listing(db: Session, listing_id: UUID, owner: Profile, payload: ListingUpdate) -> ListingOut:
    listing = _require_owner_listing(db, listing_id, owner)
    if listing.status == "reserved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "LISTING_RESERVED",
                "message": "Reserved listings cannot be edited while in a confirmed trade.",
            },
        )

    updates = payload.model_dump(exclude_unset=True)
    if "tags" in updates and updates["tags"] is not None:
        updates["tags"] = list(dict.fromkeys(t.strip().lower()[:32] for t in updates["tags"] if t.strip()))
    if "currency" in updates and updates["currency"] is not None:
        updates["currency"] = updates["currency"].upper()
    if "title" in updates and updates["title"] is not None:
        updates["title"] = updates["title"].strip()
    if "description" in updates and updates["description"] is not None:
        updates["description"] = updates["description"].strip()
    if "city" in updates and updates["city"] is not None:
        updates["city"] = updates["city"].strip()

    for key, value in updates.items():
        setattr(listing, key, value)

    db.commit()
    return get_listing_or_404(db, listing.id, current_user=owner)


def delete_listing(db: Session, listing_id: UUID, owner: Profile) -> None:
    listing = _require_owner_listing(db, listing_id, owner)
    if listing.status == "reserved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "LISTING_RESERVED",
                "message": "Cancel the active trade before removing a reserved listing.",
            },
        )
    listing.status = "removed"
    db.commit()


def replace_wanted_preferences(
    db: Session, listing_id: UUID, owner: Profile, wants: list[WantedPreferenceIn]
) -> ListingOut:
    listing = _require_owner_listing(db, listing_id, owner)
    listing.wanted_preferences.clear()
    db.flush()
    for want in wants:
        listing.wanted_preferences.append(
            WantedPreference(
                desired_title=want.desired_title.strip(),
                desired_category=want.desired_category,
                desired_description=want.desired_description.strip(),
                min_condition=want.min_condition,
                approx_value_min=want.approx_value_min,
                approx_value_max=want.approx_value_max,
            )
        )
    db.commit()
    return get_listing_or_404(db, listing.id, current_user=owner)


def add_listing_image(
    db: Session, listing_id: UUID, owner: Profile, payload: ListingImageIn
) -> ListingImage:
    listing = _require_owner_listing(db, listing_id, owner)
    if len(listing.images) >= 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "IMAGE_LIMIT_REACHED", "message": "A listing can have at most 8 photos."},
        )
    make_primary = payload.is_primary or len(listing.images) == 0
    if make_primary:
        for existing in listing.images:
            existing.is_primary = False

    img = ListingImage(
        listing_id=listing.id,
        storage_path=payload.storage_path,
        public_url=payload.public_url,
        sort_order=len(listing.images),
        is_primary=make_primary,
    )
    db.add(img)
    db.commit()
    db.refresh(img)
    return img


def remove_listing_image(db: Session, listing_id: UUID, image_id: UUID, owner: Profile) -> None:
    listing = _require_owner_listing(db, listing_id, owner)
    target = next((img for img in listing.images if img.id == image_id), None)
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "IMAGE_NOT_FOUND", "message": "Image not found on this listing."},
        )
    was_primary = target.is_primary
    db.delete(target)
    db.flush()
    if was_primary:
        remaining = db.scalar(
            select(ListingImage)
            .where(ListingImage.listing_id == listing.id)
            .order_by(asc(ListingImage.sort_order))
        )
        if remaining:
            remaining.is_primary = True
    db.commit()


def save_listing(db: Session, user: Profile, listing_id: UUID) -> None:
    listing = db.get(Listing, listing_id)
    if not listing or listing.status != "available":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "LISTING_NOT_FOUND", "message": "Available listing not found."},
        )
    existing = db.get(SavedListing, (user.id, listing_id))
    if not existing:
        db.add(SavedListing(user_id=user.id, listing_id=listing_id))
        db.commit()


def unsave_listing(db: Session, user: Profile, listing_id: UUID) -> None:
    existing = db.get(SavedListing, (user.id, listing_id))
    if existing:
        db.delete(existing)
        db.commit()


def list_saved_listings(db: Session, user: Profile) -> list[ListingOut]:
    rows = db.scalars(
        select(Listing)
        .join(SavedListing, SavedListing.listing_id == Listing.id)
        .where(SavedListing.user_id == user.id, Listing.status != "removed")
        .options(
            selectinload(Listing.owner),
            selectinload(Listing.images),
            selectinload(Listing.wanted_preferences),
        )
        .order_by(desc(SavedListing.created_at))
    ).all()
    results: list[ListingOut] = []
    for item in rows:
        dto = ListingOut.model_validate(item)
        dto.is_saved = True
        results.append(dto)
    return results
