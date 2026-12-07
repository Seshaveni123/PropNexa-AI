from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

NotificationCategory = Literal["followup", "appointment", "lead", "handoff", "system", "general"]
NotificationPriority = Literal["low", "medium", "high", "urgent"]


class NotificationCreate(BaseModel):
    agency_id: int
    user_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=255)
    message: str = Field(..., min_length=1)
    category: NotificationCategory = "general"
    priority: NotificationPriority = "medium"
    link_url: Optional[str] = Field(None, max_length=255)


class NotificationResponse(BaseModel):
    id: int
    agency_id: int
    user_id: Optional[int] = None
    title: str
    message: str
    category: str
    priority: str
    link_url: Optional[str] = None
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: List[NotificationResponse]
    unread_count: int
    total: int
