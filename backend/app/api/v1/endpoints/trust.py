from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.listing import Listing
from app.models.profile import Profile
from app.models.trade import Trade
from app.models.trust import Report, Review, UserBlock
from app.schemas.profile import ProfilePublic
from app.services.notification_service import create_notification

router = APIRouter(tags=["Trust & Safety"])


class ReviewCreateIn(BaseModel):
    trade_id: UUID
    reviewee_id: UUID
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=800)


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    trade_id: UUID
    reviewer_id: UUID
    reviewee_id: UUID
    reviewer: ProfilePublic | None = None
    rating: int
    comment: str


class ReportCreateIn(BaseModel):
    target_type: Literal["user", "listing"]
    target_id: UUID
    reason: str = Field(..., min_length=3, max_length=120)
    details: str = Field(default="", max_length=1000)


class PhoneVerifyRequestIn(BaseModel):
    phone_number: str = Field(..., min_length=7, max_length=25)


@router.post("/reviews", response_model=ReviewOut, status_code=status.HTTP_201_CREATED, summary="Rate and review a partner after a completed trade")
def create_review(
    payload: ReviewCreateIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ReviewOut:
    if payload.reviewee_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot review yourself.")

    trade = db.get(Trade, payload.trade_id)
    if not trade or trade.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "TRADE_NOT_COMPLETED", "message": "Reviews are only allowed after a completed trade."},
        )
    if current_user.id not in (trade.initiator_id, trade.responder_id) or payload.reviewee_id not in (
        trade.initiator_id,
        trade.responder_id,
    ):
        raise HTTPException(status_code=403, detail="Both users must be participants in the trade.")

    existing = db.scalar(
        select(Review.id).where(
            Review.trade_id == trade.id,
            Review.reviewer_id == current_user.id,
            Review.reviewee_id == payload.reviewee_id,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="You have already reviewed this swap.")

    review = Review(
        trade_id=trade.id,
        reviewer_id=current_user.id,
        reviewee_id=payload.reviewee_id,
        rating=payload.rating,
        comment=payload.comment.strip(),
    )
    db.add(review)
    db.flush()

    # Recompute reviewee reputation score
    avg_rating = db.scalar(
        select(func.avg(Review.rating)).where(Review.reviewee_id == payload.reviewee_id)
    )
    reviewee = db.get(Profile, payload.reviewee_id)
    if reviewee and avg_rating is not None:
        reviewee.reputation_score = round(float(avg_rating), 2)

    create_notification(
        db,
        user_id=payload.reviewee_id,
        notif_type="trade_update",
        title=f"{current_user.display_name} left you a {payload.rating}-star review",
        body=payload.comment.strip()[:160] or "Check your public profile to see your updated rating.",
        link_url=f"/users/{payload.reviewee_id}",
    )
    db.commit()
    loaded = db.scalar(select(Review).where(Review.id == review.id).options(selectinload(Review.reviewer)))
    return ReviewOut.model_validate(loaded)


@router.get("/profiles/{user_id}/reviews", response_model=list[ReviewOut], summary="List public reviews for a user")
def list_user_reviews(user_id: UUID, db: Session = Depends(get_db)) -> list[ReviewOut]:
    rows = list(
        db.scalars(
            select(Review)
            .where(Review.reviewee_id == user_id)
            .options(selectinload(Review.reviewer))
            .order_by(desc(Review.created_at))
        ).all()
    )
    return [ReviewOut.model_validate(r) for r in rows]


@router.post("/blocks/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Block a user")
def block_user(
    user_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Response:
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot block yourself.")
    if not db.get(Profile, user_id):
        raise HTTPException(status_code=404, detail="User not found.")
    if not db.get(UserBlock, (current_user.id, user_id)):
        db.add(UserBlock(blocker_id=current_user.id, blocked_id=user_id))
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/blocks/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Unblock a user")
def unblock_user(
    user_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> Response:
    existing = db.get(UserBlock, (current_user.id, user_id))
    if existing:
        db.delete(existing)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/blocks", response_model=list[ProfilePublic], summary="List users blocked by current user")
def list_blocked_users(
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[ProfilePublic]:
    profiles = list(
        db.scalars(
            select(Profile)
            .join(UserBlock, UserBlock.blocked_id == Profile.id)
            .where(UserBlock.blocker_id == current_user.id)
        ).all()
    )
    return [ProfilePublic.model_validate(p) for p in profiles]


@router.post("/reports", status_code=status.HTTP_201_CREATED, summary="Report a suspicious user or listing")
def file_report(
    payload: ReportCreateIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> dict:
    if payload.target_type == "user" and not db.get(Profile, payload.target_id):
        raise HTTPException(status_code=404, detail="Reported user not found.")
    if payload.target_type == "listing" and not db.get(Listing, payload.target_id):
        raise HTTPException(status_code=404, detail="Reported listing not found.")

    report = Report(
        reporter_id=current_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        details=payload.details.strip(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": str(report.id), "status": report.status, "message": "Report submitted for moderation review."}


@router.post("/profiles/me/phone", summary="Save optional phone number (SMS OTP verification requires Twilio/Supabase SMS config)")
def save_phone_number(
    payload: PhoneVerifyRequestIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> dict:
    current_user.phone_number = payload.phone_number.strip()
    current_user.phone_verified = False  # Requires external SMS OTP provider to mark verified
    db.commit()
    return {
        "phone_number": current_user.phone_number,
        "phone_verified": current_user.phone_verified,
        "note": "Phone number saved. Enable Supabase SMS OTP provider (e.g., Twilio) in production to send verification codes.",
    }
