from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import get_current_profile
from app.db.session import get_db
from app.models.chat import Conversation, ConversationParticipant, Message
from app.models.cycle import BarterCycle, BarterCycleParticipant
from app.models.profile import Profile
from app.models.trade import Trade
from app.models.trust import UserBlock
from app.schemas.profile import ProfilePublic
from app.services.notification_service import create_notification

router = APIRouter(prefix="/conversations", tags=["Communication"])


class ConversationCreateIn(BaseModel):
    conversation_type: Literal["direct", "trade", "cycle"]
    recipient_id: UUID | None = None
    trade_id: UUID | None = None
    cycle_id: UUID | None = None
    title: str = Field(default="", max_length=160)


class MessageCreateIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    conversation_id: UUID
    sender_id: UUID
    sender: ProfilePublic | None = None
    body: str
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    conversation_type: Literal["direct", "trade", "cycle"]
    trade_id: UUID | None
    cycle_id: UUID | None
    title: str
    participants: list[ProfilePublic]
    last_message: MessageOut | None = None
    updated_at: datetime


def _is_blocked(db: Session, u1: UUID, u2: UUID) -> bool:
    row = db.scalar(
        select(UserBlock.blocker_id).where(
            or_(
                (UserBlock.blocker_id == u1) & (UserBlock.blocked_id == u2),
                (UserBlock.blocker_id == u2) & (UserBlock.blocked_id == u1),
            )
        )
    )
    return row is not None


def _require_member(db: Session, conv_id: UUID, user: Profile) -> Conversation:
    conv = db.scalar(
        select(Conversation)
        .where(Conversation.id == conv_id)
        .options(
            selectinload(Conversation.participants).selectinload(ConversationParticipant.user),
            selectinload(Conversation.messages).selectinload(Message.sender),
        )
    )
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."},
        )
    if not any(p.user_id == user.id for p in conv.participants):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": "You are not a participant in this conversation."},
        )
    return conv


def _to_conv_out(conv: Conversation) -> ConversationOut:
    last_msg = MessageOut.model_validate(conv.messages[-1]) if conv.messages else None
    return ConversationOut(
        id=conv.id,
        conversation_type=conv.conversation_type,
        trade_id=conv.trade_id,
        cycle_id=conv.cycle_id,
        title=conv.title,
        participants=[ProfilePublic.model_validate(p.user) for p in conv.participants if p.user],
        last_message=last_msg,
        updated_at=conv.updated_at,
    )


@router.get("", response_model=list[ConversationOut], summary="List all conversations for current user")
def list_conversations(
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    conv_ids = list(
        db.scalars(
            select(ConversationParticipant.conversation_id).where(
                ConversationParticipant.user_id == current_user.id
            )
        ).all()
    )
    if not conv_ids:
        return []
    convs = list(
        db.scalars(
            select(Conversation)
            .where(Conversation.id.in_(conv_ids))
            .options(
                selectinload(Conversation.participants).selectinload(ConversationParticipant.user),
                selectinload(Conversation.messages).selectinload(Message.sender),
            )
            .order_by(desc(Conversation.updated_at))
        ).all()
    )
    return [_to_conv_out(c) for c in convs]


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED, summary="Create or get a 1:1, trade, or cycle conversation")
def create_or_get_conversation(
    payload: ConversationCreateIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ConversationOut:
    member_ids: list[UUID] = [current_user.id]
    title = payload.title.strip()

    if payload.conversation_type == "direct":
        if not payload.recipient_id or payload.recipient_id == current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "INVALID_RECIPIENT", "message": "Provide another user's ID."},
            )
        other = db.get(Profile, payload.recipient_id)
        if not other or other.is_suspended:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipient not found.")
        if _is_blocked(db, current_user.id, other.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "USER_BLOCKED", "message": "Messaging is unavailable with this user."},
            )
        # Check for existing 1:1 conversation between the two users
        my_convs = list(
            db.scalars(
                select(Conversation)
                .join(ConversationParticipant, ConversationParticipant.conversation_id == Conversation.id)
                .where(
                    Conversation.conversation_type == "direct",
                    ConversationParticipant.user_id == current_user.id,
                )
                .options(
                    selectinload(Conversation.participants).selectinload(ConversationParticipant.user),
                    selectinload(Conversation.messages).selectinload(Message.sender),
                )
            ).all()
        )
        for existing in my_convs:
            pids = {p.user_id for p in existing.participants}
            if pids == {current_user.id, other.id}:
                return _to_conv_out(existing)
        member_ids.append(other.id)
        title = title or other.display_name

    elif payload.conversation_type == "trade":
        if not payload.trade_id:
            raise HTTPException(status_code=400, detail="trade_id is required.")
        trade = db.get(Trade, payload.trade_id)
        if not trade or current_user.id not in (trade.initiator_id, trade.responder_id):
            raise HTTPException(status_code=403, detail="Not a participant in this trade.")
        existing = db.scalar(
            select(Conversation)
            .where(Conversation.trade_id == trade.id)
            .options(
                selectinload(Conversation.participants).selectinload(ConversationParticipant.user),
                selectinload(Conversation.messages).selectinload(Message.sender),
            )
        )
        if existing:
            return _to_conv_out(existing)
        for pid in (trade.initiator_id, trade.responder_id):
            if pid and pid not in member_ids:
                member_ids.append(pid)
        title = title or f"Trade Chat #{str(trade.id)[:8]}"

    elif payload.conversation_type == "cycle":
        if not payload.cycle_id:
            raise HTTPException(status_code=400, detail="cycle_id is required.")
        cycle = db.scalar(
            select(BarterCycle)
            .where(BarterCycle.id == payload.cycle_id)
            .options(selectinload(BarterCycle.participants))
        )
        if not cycle or not any(p.user_id == current_user.id for p in cycle.participants):
            raise HTTPException(status_code=403, detail="Not a participant in this cycle.")
        existing = db.scalar(
            select(Conversation)
            .where(Conversation.cycle_id == cycle.id)
            .options(
                selectinload(Conversation.participants).selectinload(ConversationParticipant.user),
                selectinload(Conversation.messages).selectinload(Message.sender),
            )
        )
        if existing:
            return _to_conv_out(existing)
        for p in cycle.participants:
            if p.user_id not in member_ids:
                member_ids.append(p.user_id)
        title = title or f"{cycle.cycle_length}-Person Cycle Group Chat"

    conv = Conversation(
        conversation_type=payload.conversation_type,
        trade_id=payload.trade_id,
        cycle_id=payload.cycle_id,
        title=title,
    )
    db.add(conv)
    db.flush()
    for uid in member_ids:
        db.add(ConversationParticipant(conversation_id=conv.id, user_id=uid))
    db.commit()
    return _to_conv_out(_require_member(db, conv.id, current_user))


@router.get("/{conversation_id}/messages", response_model=list[MessageOut], summary="Get message history")
def get_messages(
    conversation_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> list[MessageOut]:
    conv = _require_member(db, conversation_id, current_user)
    return [MessageOut.model_validate(m) for m in conv.messages[-limit:]]


@router.post("/{conversation_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED, summary="Send a message in a conversation")
def send_message(
    conversation_id: UUID,
    payload: MessageCreateIn,
    current_user: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> MessageOut:
    conv = _require_member(db, conversation_id, current_user)
    body = payload.body.strip()
    if not body:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    if conv.conversation_type == "direct":
        for p in conv.participants:
            if p.user_id != current_user.id and _is_blocked(db, current_user.id, p.user_id):
                raise HTTPException(status_code=403, detail="Messaging is blocked between these users.")

    msg = Message(conversation_id=conv.id, sender_id=current_user.id, body=body)
    conv.updated_at = datetime.now(timezone.utc)
    db.add(msg)
    db.flush()

    for p in conv.participants:
        if p.user_id != current_user.id:
            create_notification(
                db,
                user_id=p.user_id,
                notif_type="message",
                title=f"New message from {current_user.display_name}",
                body=body[:120],
                link_url=f"/dashboard/messages?c={conv.id}",
                metadata={"conversation_id": str(conv.id)},
            )
    db.commit()
    db.refresh(msg)
    loaded = db.scalar(select(Message).where(Message.id == msg.id).options(selectinload(Message.sender)))
    return MessageOut.model_validate(loaded)
