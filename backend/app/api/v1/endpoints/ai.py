from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.ai.fallback_provider import local_semantic_similarity
from app.ai.service import (
    analyze_item_image,
    draft_from_text,
    estimate_indicative_value,
    get_ai_provider,
)
from app.core.rate_limit import limiter
from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.listing import Listing
from app.models.profile import Profile
from app.schemas.listing import CategoryType, ConditionType, ListingOut

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


class DraftListingIn(BaseModel):
    rough_text: str = Field(..., min_length=5, max_length=1000)


class AnalyzeImageIn(BaseModel):
    image_url: str | None = Field(default=None, max_length=1200)
    filename_hint: str = Field(default="", max_length=200)


class EstimateValueIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    category: CategoryType
    condition: ConditionType
    description: str = Field(default="", max_length=2000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    listing_id: UUID | None = None


@router.get("/status", summary="Check active AI provider mode")
def ai_status() -> dict:
    provider = get_ai_provider()
    return {
        "provider": provider.name,
        "external_llm_enabled": provider.name != "fallback_heuristic",
        "disclaimer": "AI assists listing quality and matching; humans approve all swaps.",
    }


@router.post("/draft-listing", summary="Convert a rough note into a structured listing draft")
@limiter.limit("12/minute")
def ai_draft_listing(
    request: Request,
    payload: DraftListingIn,
    _: Profile = Depends(get_current_profile),
) -> dict:
    return asdict(draft_from_text(payload.rough_text))


@router.post("/analyze-image", summary="Suggest item title, category, description, and tags from an image")
@limiter.limit("10/minute")
def ai_analyze_image(
    request: Request,
    payload: AnalyzeImageIn,
    _: Profile = Depends(get_current_profile),
) -> dict:
    if not payload.image_url and not payload.filename_hint.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "MISSING_INPUT", "message": "Provide an image_url or filename_hint."},
        )
    return asdict(analyze_item_image(payload.image_url, payload.filename_hint))


@router.post("/estimate-value", summary="Suggest an indicative approximate value range with uncertainty disclaimer")
@limiter.limit("15/minute")
def ai_estimate_value(
    request: Request,
    payload: EstimateValueIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> dict:
    result = asdict(
        estimate_indicative_value(
            title=payload.title,
            category=payload.category,
            condition=payload.condition,
            description=payload.description,
            currency=payload.currency,
        )
    )
    if payload.listing_id:
        listing = db.get(Listing, payload.listing_id)
        if listing and listing.owner_id == current_user.id:
            listing.ai_valuation = result
            db.commit()
    return result


@router.get(
    "/recommendations",
    summary="Semantic item recommendations & alternatives based on user wants and listings",
)
@limiter.limit("20/minute")
def ai_recommendations(
    request: Request,
    q: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=8, ge=1, le=20),
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[dict]:
    my_wants_rows = list(
        db.scalars(
            select(Listing)
            .where(Listing.owner_id == current_user.id, Listing.status == "available")
            .options(selectinload(Listing.wanted_preferences))
        ).all()
    )
    queries: list[str] = []
    if q and q.strip():
        queries.append(q.strip())
    for l in my_wants_rows:
        for w in l.wanted_preferences:
            queries.append(f"{w.desired_title} {w.desired_description}".strip())

    others = list(
        db.scalars(
            select(Listing)
            .where(Listing.owner_id != current_user.id, Listing.status == "available")
            .options(
                selectinload(Listing.owner),
                selectinload(Listing.images),
                selectinload(Listing.wanted_preferences),
            )
            .order_by(desc(Listing.created_at))
            .limit(100)
        ).all()
    )

    if not queries:
        return [
            {
                "listing": ListingOut.model_validate(item).model_dump(mode="json"),
                "score": 0.5,
                "reason": "Popular recent community listing (add wanted items to personalize).",
            }
            for item in others[:limit]
        ]

    scored = []
    for item in others:
        item_text = f"{item.title} {item.description} {' '.join(item.tags or [])}"
        best_score = 0.0
        best_query = ""
        for qry in queries:
            s = local_semantic_similarity(qry, item_text)
            if s > best_score:
                best_score = s
                best_query = qry
        if best_score >= 0.15:
            scored.append(
                {
                    "listing": ListingOut.model_validate(item).model_dump(mode="json"),
                    "score": round(best_score, 4),
                    "reason": f"Semantically aligned ({round(best_score * 100)}%) with '{best_query[:60]}'",
                }
            )

    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored[:limit]
