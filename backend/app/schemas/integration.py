from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class IntegrationConnectionResponse(BaseModel):
    id: Optional[int] = None
    agency_id: int
    user_id: Optional[int] = None
    provider: Literal["whatsapp", "email", "google_calendar"]
    status: str = "not_connected"
    display_label: Optional[str] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    has_credentials: bool = False
    masked_credential_preview: Optional[str] = None
    token_expires_at: Optional[datetime] = None
    last_tested_at: Optional[datetime] = None
    last_error: Optional[str] = None
    updated_at: Optional[datetime] = None


class WhatsAppConnectRequest(BaseModel):
    phone_number_id: str = Field(..., min_length=3, max_length=120)
    waba_id: Optional[str] = Field(default=None, max_length=120)
    business_phone: str = Field(..., min_length=5, max_length=50)
    access_token: Optional[str] = Field(default=None, min_length=10)
    app_secret: Optional[str] = Field(default=None)
    verify_token: Optional[str] = Field(default=None, max_length=120)


class EmailConfigureRequest(BaseModel):
    provider_type: Literal["smtp", "sendgrid", "resend"] = "smtp"
    sender_email: str = Field(..., min_length=5, max_length=255)
    sender_name: str = Field(default="PropNexa Real Estate", max_length=120)
    smtp_host: Optional[str] = Field(default=None, max_length=255)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: Optional[str] = Field(default=None, max_length=255)
    smtp_password: Optional[str] = None
    use_tls: bool = True
    api_key: Optional[str] = None


class GoogleCalendarConnectConfigRequest(BaseModel):
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    redirect_uri: Optional[str] = None
    calendar_id: str = "primary"


class IntegrationTestRequest(BaseModel):
    test_recipient: Optional[str] = None


class IntegrationTestResponse(BaseModel):
    provider: str
    success: bool
    status: str
    detail: str
    tested_at: datetime


class CommunicationTemplateCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    channel: Literal["whatsapp", "email"]
    category: str = Field(default="general", max_length=50)
    subject: Optional[str] = Field(default=None, max_length=255)
    body: str = Field(..., min_length=2)
    provider_template_name: Optional[str] = Field(default=None, max_length=160)
    language_code: str = Field(default="en", max_length=16)
    approval_status: Literal["approved", "pending", "draft"] = "approved"


class CommunicationTemplateResponse(BaseModel):
    id: int
    agency_id: int
    name: str
    channel: str
    category: str
    subject: Optional[str] = None
    body: str
    provider_template_name: Optional[str] = None
    language_code: str
    approval_status: str
    is_active: bool
    created_at: datetime


class SendWhatsAppRequest(BaseModel):
    lead_id: Optional[int] = None
    to_phone: Optional[str] = Field(default=None, max_length=50)
    message_type: Literal["text", "template"] = "template"
    body: Optional[str] = None
    template_id: Optional[int] = None
    template_name: Optional[str] = None
    template_params: List[str] = Field(default_factory=list)
    property_id: Optional[int] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=160)


class SendEmailRequest(BaseModel):
    lead_id: Optional[int] = None
    to_email: Optional[str] = Field(default=None, max_length=255)
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1)
    template_id: Optional[int] = None
    property_id: Optional[int] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=160)


class CommunicationMessageResponse(BaseModel):
    id: int
    agency_id: int
    lead_id: Optional[int] = None
    lead_name: Optional[str] = None
    user_id: Optional[int] = None
    sender_name: Optional[str] = None
    channel: str
    direction: str
    provider: str
    recipient_address: str
    sender_address: Optional[str] = None
    subject: Optional[str] = None
    body: str
    template_name: Optional[str] = None
    external_message_id: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    retry_count: int = 0
    consent_verified: bool = True
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    created_at: datetime


class CommunicationListResponse(BaseModel):
    items: List[CommunicationMessageResponse]
    total: int
    whatsapp_count: int = 0
    email_count: int = 0
    failed_count: int = 0
    pending_count: int = 0


class AutomationRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    trigger_event: str = Field(..., max_length=64)
    channel: Literal["whatsapp", "email", "in_app"] = "email"
    template_id: Optional[int] = None
    delay_minutes: int = Field(default=0, ge=0, le=10080)
    require_rep_review: bool = False
    is_enabled: bool = False
    config: Dict[str, Any] = Field(default_factory=dict)


class AutomationRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    trigger_event: Optional[str] = Field(default=None, max_length=64)
    channel: Optional[Literal["whatsapp", "email", "in_app"]] = None
    template_id: Optional[int] = None
    delay_minutes: Optional[int] = Field(default=None, ge=0, le=10080)
    require_rep_review: Optional[bool] = None
    is_enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None


class AutomationRuleResponse(BaseModel):
    id: int
    agency_id: int
    name: str
    trigger_event: str
    channel: str
    template_id: Optional[int] = None
    delay_minutes: int
    require_rep_review: bool
    is_enabled: bool
    config: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class AutomationExecutionLogResponse(BaseModel):
    id: int
    agency_id: int
    rule_id: Optional[int] = None
    lead_id: Optional[int] = None
    appointment_id: Optional[int] = None
    followup_id: Optional[int] = None
    communication_message_id: Optional[int] = None
    status: str
    detail: str
    created_at: datetime


class CalendarSyncStatusResponse(BaseModel):
    provider: str = "google_calendar"
    connected: bool = False
    status: str = "not_connected"
    account_email: Optional[str] = None
    calendar_id: str = "primary"
    synced_appointments_count: int = 0
    failed_sync_count: int = 0
    last_error: Optional[str] = None
    calendars: List[Dict[str, Any]] = Field(default_factory=list)


class CalendarSyncRequest(BaseModel):
    appointment_id: Optional[int] = None
    calendar_id: Optional[str] = None


class BackgroundJobResponse(BaseModel):
    id: int
    agency_id: int
    job_type: str
    status: str
    attempts: int
    max_attempts: int
    last_error: Optional[str] = None
    next_run_at: datetime
    created_at: datetime
