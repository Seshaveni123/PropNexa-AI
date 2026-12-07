from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.chat import LeadContextSchema, RetrievedSourceSchema


class VoiceSessionCreate(BaseModel):
    session_id: Optional[str] = None
    lead_id: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None


class VoiceSessionResponse(BaseModel):
    session_id: str
    agency_id: int
    lead_id: Optional[int] = None
    lead_name: Optional[str] = None
    channel: str = "voice"
    status: str = "in_progress"
    duration_seconds: int = 0
    handoff_status: Optional[str] = None
    handoff_reason: Optional[str] = None
    assigned_rep_id: Optional[int] = None
    assigned_rep_name: Optional[str] = None
    started_at: datetime
    last_message_at: datetime
    message_count: int = 0


class VoiceMessageRequest(BaseModel):
    message: str = Field(..., min_length=1)
    speaker_name: Optional[str] = None
    request_id: Optional[str] = None


class VoiceMessageResponse(BaseModel):
    session_id: str
    reply: str
    tools_used: List[str] = []
    retrieved_sources: List[RetrievedSourceSchema] = []
    embedded_properties: List[Dict[str, Any]] = []
    lead_context: LeadContextSchema
    duration_seconds: int = 0
    handoff_suggested: bool = False


class VoiceCompleteRequest(BaseModel):
    duration_seconds: Optional[int] = None


class VoiceHandoffRequest(BaseModel):
    reason: str = Field(..., min_length=2)
    notes: Optional[str] = None
    assigned_rep_id: Optional[int] = None


class VoiceHandoffResponse(BaseModel):
    handoff_id: int
    session_id: str
    agency_id: int
    lead_id: Optional[int] = None
    status: str
    reason: str
    assigned_rep_id: Optional[int] = None
    assigned_rep_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    message: str


class TranscriptMessageResponse(BaseModel):
    id: int
    session_id: str
    role: str
    speaker_name: Optional[str] = None
    content: str
    tools_used: List[str] = []
    embedded_properties: List[Dict[str, Any]] = []
    created_at: datetime


class VoiceTranscriptResponse(BaseModel):
    session_id: str
    agency_id: int
    status: str
    duration_seconds: int
    messages: List[TranscriptMessageResponse]
    summary: Optional[Dict[str, Any]] = None
