from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.profile import Profile


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    notif_type: str,
    title: str,
    body: str = "",
    link_url: str | None = None,
    metadata: dict | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        type=notif_type,
        title=title[:160],
        body=body[:600],
        link_url=link_url,
        meta=metadata or {},
    )
    db.add(notif)
    return notif


def list_notifications(
    db: Session, user: Profile, *, limit: int = 20, offset: int = 0
) -> tuple[list[Notification], int, int]:
    total = int(
        db.scalar(
            select(func.count()).select_from(Notification).where(Notification.user_id == user.id)
        )
        or 0
    )
    unread_count = int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        )
        or 0
    )
    items = list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(desc(Notification.created_at))
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total, unread_count


def mark_read(db: Session, user: Profile, notification_id: UUID) -> Notification:
    notif = db.get(Notification, notification_id)
    if not notif or notif.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOTIFICATION_NOT_FOUND", "message": "Notification not found."},
        )
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


def mark_all_read(db: Session, user: Profile) -> int:
    res = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return int(res.rowcount or 0)
