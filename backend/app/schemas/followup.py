from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

FollowUpType = Literal["call", "whatsapp", "email", "meeting", "site_visit", "general"]
FollowUpPriority = Literal["low", "medium", "high", "urgent"]
FollowUpStatus = Literal["pending", "completed", "missed", "cancelled"]


class FollowUpBase(BaseModel):
    lead_id: int = Field(..., gt=0, description="Lead ID to associate follow-up with")
    assigned_rep_id: Optional[int] = Field(None, description="Assigned sales representative ID")
    title: str = Field(..., min_length=2, max_length=255, description="Follow-up task title")
    description: Optional[str] = Field(None, description="Detailed follow-up notes or briefing")
    followup_type: FollowUpType = Field("call", description="Communication channel or action type")
    scheduled_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="Scheduled date (YYYY-MM-DD)")
    scheduled_time: str = Field("10:00", min_length=4, max_length=20, description="Scheduled time (HH:MM)")
    priority: FollowUpPriority = Field("medium", description="Priority level")
    reminder_minutes_before: int = Field(60, ge=0, le=10080, description="Reminder alert trigger before task")


class FollowUpCreate(FollowUpBase):
    pass


class FollowUpUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    followup_type: Optional[FollowUpType] = None
    scheduled_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    scheduled_time: Optional[str] = Field(None, min_length=4, max_length=20)
    priority: Optional[FollowUpPriority] = None
    status: Optional[FollowUpStatus] = None
    assigned_rep_id: Optional[int] = None
    reminder_minutes_before: Optional[int] = Field(None, ge=0, le=10080)
    completion_notes: Optional[str] = None


class FollowUpCompleteRequest(BaseModel):
    completion_notes: Optional[str] = Field(None, description="Notes recorded upon completing follow-up")


class FollowUpRescheduleRequest(BaseModel):
    scheduled_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    scheduled_time: str = Field(..., min_length=4, max_length=20)
    reason: Optional[str] = Field(None, max_length=500)


class FollowUpResponse(BaseModel):
    id: int
    agency_id: int
    lead_id: int
    lead_name: Optional[str] = None
    lead_phone: Optional[str] = None
    lead_temperature: Optional[str] = None
    lead_status: Optional[str] = None
    assigned_rep_id: Optional[int] = None
    assigned_rep_name: Optional[str] = None
    title: str
    description: Optional[str] = None
    followup_type: str
    scheduled_date: str
    scheduled_time: str
    priority: str
    status: str
    reminder_minutes_before: int
    completion_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FollowUpListResponse(BaseModel):
    items: List[FollowUpResponse]
    total: int
    today_count: int = 0
    overdue_count: int = 0
    upcoming_count: int = 0
    completed_count: int = 0


class FollowUpSuggestion(BaseModel):
    id: str
    lead_id: int
    lead_name: str
    lead_phone: Optional[str] = None
    lead_temperature: str
    lead_status: str
    suggested_title: str
    suggested_type: str
    suggested_priority: str
    suggested_date: str
    suggested_time: str
    reason: str
    context_source: str
