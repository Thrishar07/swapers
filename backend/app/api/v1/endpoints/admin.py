from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_roles
from app.db.session import get_db
from app.models.cycle import BarterCycle
from app.models.listing import Listing
from app.models.profile import Profile
from app.models.trade import Trade
from app.models.trust import Report

router = APIRouter(prefix="/admin", tags=["Admin Moderation"])


class SuspendIn(BaseModel):
    is_suspended: bool


class ResolveReportIn(BaseModel):
    status: Literal["reviewing", "resolved", "dismissed"]
    admin_note: str = Field(default="", max_length=500)
    remove_target_listing: bool = False


@router.get("/stats", summary="Platform statistics & category breakdown (Admin only)")
def admin_stats(
    _: Profile = Depends(require_roles("admin", "moderator")),
    db: Session = Depends(get_db),
) -> dict:
    cat_rows = db.execute(
        select(Listing.category, func.count())
        .where(Listing.status == "available")
        .group_by(Listing.category)
    ).all()
    return {
        "total_users": int(db.scalar(select(func.count()).select_from(Profile)) or 0),
        "suspended_users": int(
            db.scalar(select(func.count()).select_from(Profile).where(Profile.is_suspended.is_(True))) or 0
        ),
        "active_listings": int(
            db.scalar(select(func.count()).select_from(Listing).where(Listing.status == "available")) or 0
        ),
        "reserved_listings": int(
            db.scalar(select(func.count()).select_from(Listing).where(Listing.status == "reserved")) or 0
        ),
        "completed_trades": int(
            db.scalar(select(func.count()).select_from(Trade).where(Trade.status == "completed")) or 0
        ),
        "pending_trades": int(
            db.scalar(
                select(func.count()).select_from(Trade).where(Trade.status.in_(("pending", "negotiating")))
            )
            or 0
        ),
        "active_cycles": int(
            db.scalar(
                select(func.count())
                .select_from(BarterCycle)
                .where(BarterCycle.status.in_(("suggested", "pending_approvals", "confirmed")))
            )
            or 0
        ),
        "open_reports": int(
            db.scalar(
                select(func.count()).select_from(Report).where(Report.status.in_(("open", "reviewing")))
            )
            or 0
        ),
        "listings_by_category": {row[0]: int(row[1]) for row in cat_rows},
    }


@router.get("/users", summary="List registered users for management (Admin only)")
def admin_list_users(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    _: Profile = Depends(require_roles("admin", "moderator")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Profile).order_by(desc(Profile.created_at)).limit(limit)
    if q and q.strip():
        stmt = stmt.where(Profile.display_name.ilike(f"%{q.strip()}%"))
    users = list(db.scalars(stmt).all())
    return [
        {
            "id": str(u.id),
            "display_name": u.display_name,
            "city": u.city,
            "role": u.role,
            "reputation_score": float(u.reputation_score),
            "completed_trades_count": u.completed_trades_count,
            "is_suspended": u.is_suspended,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.patch("/users/{user_id}/suspend", summary="Suspend or reinstate a user account (Admin only)")
def admin_suspend_user(
    user_id: UUID,
    payload: SuspendIn,
    admin: Profile = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot suspend your own admin account.")
    target = db.get(Profile, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    target.is_suspended = payload.is_suspended
    db.commit()
    return {"id": str(target.id), "is_suspended": target.is_suspended}


@router.get("/reports", summary="Moderation reports queue (Admin/Moderator)")
def admin_list_reports(
    report_status: str | None = Query(default=None, alias="status"),
    _: Profile = Depends(require_roles("admin", "moderator")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Report).options(selectinload(Report.reporter)).order_by(desc(Report.created_at))
    if report_status:
        stmt = stmt.where(Report.status == report_status)
    rows = list(db.scalars(stmt.limit(100)).all())
    return [
        {
            "id": str(r.id),
            "reporter_name": r.reporter.display_name if r.reporter else "Unknown",
            "target_type": r.target_type,
            "target_id": str(r.target_id),
            "reason": r.reason,
            "details": r.details,
            "status": r.status,
            "admin_note": r.admin_note,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.patch("/reports/{report_id}", summary="Resolve or dismiss a moderation report")
def admin_resolve_report(
    report_id: UUID,
    payload: ResolveReportIn,
    admin: Profile = Depends(require_roles("admin", "moderator")),
    db: Session = Depends(get_db),
) -> dict:
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    report.status = payload.status
    report.admin_note = payload.admin_note.strip()
    report.resolved_by = admin.id
    report.updated_at = datetime.now(timezone.utc)

    if payload.remove_target_listing and report.target_type == "listing":
        listing = db.get(Listing, report.target_id)
        if listing and listing.status != "removed":
            listing.status = "removed"

    db.commit()
    return {"id": str(report.id), "status": report.status}


@router.delete("/listings/{listing_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a violating listing")
def admin_remove_listing(
    listing_id: UUID,
    _: Profile = Depends(require_roles("admin", "moderator")),
    db: Session = Depends(get_db),
) -> Response:
    listing = db.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found.")
    listing.status = "removed"
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
