from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.notification import NotificationListOut, NotificationOut
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListOut, summary="List notifications and unread count")
def list_my_notifications(
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> NotificationListOut:
    items, total, unread_count = notification_service.list_notifications(
        db, current_user, limit=limit, offset=offset
    )
    return NotificationListOut(
        items=[NotificationOut.model_validate(i) for i in items],
        total=total,
        unread_count=unread_count,
        limit=limit,
        offset=offset,
    )


@router.patch("/{notification_id}/read", response_model=NotificationOut, summary="Mark notification read")
def mark_notification_read(
    notification_id: UUID,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return NotificationOut.model_validate(
        notification_service.mark_read(db, current_user, notification_id)
    )


@router.post("/read-all", summary="Mark all notifications as read")
def mark_all_notifications_read(
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> dict:
    updated = notification_service.mark_all_read(db, current_user)
    return {"marked_read": updated}
