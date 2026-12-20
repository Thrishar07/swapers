from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

NotificationType = Literal["match", "cycle_invite", "trade_update", "message", "moderation"]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    user_id: UUID
    type: NotificationType
    title: str
    body: str
    link_url: str | None
    metadata: dict = Field(default_factory=dict, validation_alias="meta")
    is_read: bool
    created_at: datetime


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int
    limit: int
    offset: int
