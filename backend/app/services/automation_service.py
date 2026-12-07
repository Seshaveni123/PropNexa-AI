from datetime import date, datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
import httpx
from sqlalchemy.orm import Session

from app.models.entities import Appointment, FollowUp, Notification
from app.models.integration import (
    AutomationExecutionLog,
    AutomationRule,
    CommunicationTemplate,
)
from app.models.lead import Lead
from app.schemas.integration import (
    AutomationExecutionLogResponse,
    AutomationRuleCreate,
    AutomationRuleResponse,
    AutomationRuleUpdate,
    SendEmailRequest,
    SendWhatsAppRequest,
)
from app.services.communication_service import (
    ensure_default_templates,
    send_email_message,
    send_whatsapp_message,
)
from app.services.integration_service import get_connection_record


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _safe_json_dict(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _rule_to_response(rule: AutomationRule) -> AutomationRuleResponse:
    return AutomationRuleResponse(
        id=rule.id,
        agency_id=rule.agency_id,
        name=rule.name,
        trigger_event=rule.trigger_event,
        channel=rule.channel,
        template_id=rule.template_id,
        delay_minutes=rule.delay_minutes,
        require_rep_review=rule.require_rep_review,
        is_enabled=rule.is_enabled,
        config=_safe_json_dict(rule.config_json),
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def _log_to_response(log: AutomationExecutionLog) -> AutomationExecutionLogResponse:
    return AutomationExecutionLogResponse(
        id=log.id,
        agency_id=log.agency_id,
        rule_id=log.rule_id,
        lead_id=log.lead_id,
        appointment_id=log.appointment_id,
        followup_id=log.followup_id,
        communication_message_id=log.communication_message_id,
        status=log.status,
        detail=log.detail,
        created_at=log.created_at,
    )


def ensure_default_rules(db: Session, agency_id: int) -> List[AutomationRule]:
    existing = (
        db.query(AutomationRule)
        .filter(AutomationRule.agency_id == agency_id)
        .order_by(AutomationRule.id.asc())
        .all()
    )
    if existing:
        return existing

    templates = ensure_default_templates(db, agency_id)
    tpl_by_key = {(t.channel, t.category): t.id for t in templates}

    defaults = [
        AutomationRule(
            agency_id=agency_id,
            name="New Lead Welcome (WhatsApp)",
            trigger_event="lead_created",
            channel="whatsapp",
            template_id=tpl_by_key.get(("whatsapp", "welcome")),
            delay_minutes=0,
            require_rep_review=True,
            is_enabled=False,
            config_json=json.dumps({"description": "Send welcome WhatsApp template to newly created leads."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="New Lead Welcome Dossier (Email)",
            trigger_event="lead_created",
            channel="email",
            template_id=tpl_by_key.get(("email", "welcome")),
            delay_minutes=0,
            require_rep_review=False,
            is_enabled=False,
            config_json=json.dumps({"description": "Send welcome email to newly registered leads with email consent."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="Site Visit Confirmation (WhatsApp)",
            trigger_event="appointment_scheduled",
            channel="whatsapp",
            template_id=tpl_by_key.get(("whatsapp", "appointment_confirmation")),
            delay_minutes=0,
            require_rep_review=False,
            is_enabled=False,
            config_json=json.dumps({"description": "Send WhatsApp confirmation when a site visit is booked."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="Site Visit Confirmation (Email)",
            trigger_event="appointment_scheduled",
            channel="email",
            template_id=tpl_by_key.get(("email", "appointment_confirmation")),
            delay_minutes=0,
            require_rep_review=False,
            is_enabled=False,
            config_json=json.dumps({"description": "Email buyer confirmation details for scheduled appointments."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="Appointment Update Notice (Email)",
            trigger_event="appointment_rescheduled",
            channel="email",
            template_id=tpl_by_key.get(("email", "reschedule")),
            delay_minutes=0,
            require_rep_review=False,
            is_enabled=False,
            config_json=json.dumps({"description": "Notify buyers when an appointment is rescheduled or cancelled."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="Follow-up Reminder (WhatsApp)",
            trigger_event="followup_created",
            channel="whatsapp",
            template_id=tpl_by_key.get(("whatsapp", "followup_reminder")),
            delay_minutes=0,
            require_rep_review=True,
            is_enabled=False,
            config_json=json.dumps({"description": "Prepare WhatsApp reminder draft when a follow-up is scheduled."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="High-Priority Hot Lead Rep Alert",
            trigger_event="high_priority_lead",
            channel="in_app",
            template_id=None,
            delay_minutes=0,
            require_rep_review=False,
            is_enabled=True,
            config_json=json.dumps({"description": "Immediately alert assigned rep when a lead becomes HOT / high score."}),
        ),
        AutomationRule(
            agency_id=agency_id,
            name="Overdue Follow-up Escalation Alert",
            trigger_event="followup_overdue",
            channel="in_app",
            template_id=None,
            delay_minutes=0,
            require_rep_review=False,
            is_enabled=True,
            config_json=json.dumps({"description": "Notify rep when a scheduled follow-up becomes overdue."}),
        ),
    ]
    db.add_all(defaults)
    db.commit()
    for r in defaults:
        db.refresh(r)
    return defaults


def list_rules(db: Session, agency_id: int) -> List[AutomationRuleResponse]:
    rules = ensure_default_rules(db, agency_id)
    return [_rule_to_response(r) for r in rules]


def create_rule(
    db: Session, agency_id: int, payload: AutomationRuleCreate
) -> AutomationRuleResponse:
    if payload.template_id is not None:
        tpl = (
            db.query(CommunicationTemplate)
            .filter(
                CommunicationTemplate.id == payload.template_id,
                CommunicationTemplate.agency_id == agency_id,
            )
            .first()
        )
        if not tpl:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Template #{payload.template_id} not found.",
            )

    rule = AutomationRule(
        agency_id=agency_id,
        name=payload.name.strip(),
        trigger_event=payload.trigger_event.strip(),
        channel=payload.channel,
        template_id=payload.template_id,
        delay_minutes=payload.delay_minutes,
        require_rep_review=payload.require_rep_review,
        is_enabled=payload.is_enabled,
        config_json=json.dumps(payload.config or {}),
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_to_response(rule)


def update_rule(
    db: Session, agency_id: int, rule_id: int, payload: AutomationRuleUpdate
) -> AutomationRuleResponse:
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.agency_id == agency_id)
        .first()
    )
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Automation rule #{rule_id} not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "config" in updates:
        rule.config_json = json.dumps(updates.pop("config") or {})
    for field, val in updates.items():
        setattr(rule, field, val)

    db.commit()
    db.refresh(rule)
    return _rule_to_response(rule)


def toggle_rule(
    db: Session, agency_id: int, rule_id: int, is_enabled: bool
) -> AutomationRuleResponse:
    rule = (
        db.query(AutomationRule)
        .filter(AutomationRule.id == rule_id, AutomationRule.agency_id == agency_id)
        .first()
    )
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Automation rule #{rule_id} not found.",
        )
    rule.is_enabled = is_enabled
    db.commit()
    db.refresh(rule)
    return _rule_to_response(rule)


def list_execution_logs(
    db: Session,
    agency_id: int,
    rule_id: Optional[int] = None,
    limit: int = 100,
) -> List[AutomationExecutionLogResponse]:
    query = db.query(AutomationExecutionLog).filter(
        AutomationExecutionLog.agency_id == agency_id
    )
    if rule_id is not None:
        query = query.filter(AutomationExecutionLog.rule_id == rule_id)
    logs = (
        query.order_by(AutomationExecutionLog.created_at.desc(), AutomationExecutionLog.id.desc())
        .limit(limit)
        .all()
    )
    return [_log_to_response(l) for l in logs]


def _record_log(
    db: Session,
    agency_id: int,
    rule: AutomationRule,
    status_val: str,
    detail: str,
    lead_id: Optional[int] = None,
    appointment_id: Optional[int] = None,
    followup_id: Optional[int] = None,
    communication_message_id: Optional[int] = None,
    idempotency_key: Optional[str] = None,
) -> AutomationExecutionLog:
    row = AutomationExecutionLog(
        agency_id=agency_id,
        rule_id=rule.id,
        lead_id=lead_id,
        appointment_id=appointment_id,
        followup_id=followup_id,
        communication_message_id=communication_message_id,
        status=status_val,
        detail=detail,
        idempotency_key=idempotency_key,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _execute_rule_for_lead(
    db: Session,
    agency_id: int,
    rule: AutomationRule,
    lead: Lead,
    idempotency_key: str,
    appointment_id: Optional[int] = None,
    followup_id: Optional[int] = None,
    property_id: Optional[int] = None,
    context_extra: Optional[Dict[str, Any]] = None,
    http_client: Optional[httpx.Client] = None,
) -> None:
    # Duplicate execution guard
    existing_log = (
        db.query(AutomationExecutionLog)
        .filter(
            AutomationExecutionLog.agency_id == agency_id,
            AutomationExecutionLog.idempotency_key == idempotency_key,
        )
        .first()
    )
    if existing_log:
        return

    lead_name = lead.full_name or lead.name or f"Lead #{lead.id}"

    if rule.channel == "in_app":
        notif = Notification(
            agency_id=agency_id,
            user_id=lead.assigned_rep_id,
            title=f"Automation: {rule.name}",
            message=f"{lead_name} triggered '{rule.trigger_event}'.",
            category="automation",
            priority="high",
            link_url=f"/leads/{lead.id}",
        )
        db.add(notif)
        db.flush()
        _record_log(
            db,
            agency_id,
            rule,
            "executed",
            f"In-app alert created for {lead_name}.",
            lead_id=lead.id,
            appointment_id=appointment_id,
            followup_id=followup_id,
            idempotency_key=idempotency_key,
        )
        return

    # Consent & opt-out checks before sending any external communication
    if lead.opted_out:
        _record_log(
            db,
            agency_id,
            rule,
            "skipped_opt_out",
            f"Skipped '{rule.name}': buyer {lead_name} opted out.",
            lead_id=lead.id,
            appointment_id=appointment_id,
            followup_id=followup_id,
            idempotency_key=idempotency_key,
        )
        return

    if rule.channel == "whatsapp":
        if not lead.whatsapp_opt_in:
            _record_log(
                db,
                agency_id,
                rule,
                "skipped_opt_out",
                f"Skipped WhatsApp automation: buyer {lead_name} has not opted in.",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
            return
        phone = lead.whatsapp_number or lead.phone_number or lead.phone
        if not phone:
            _record_log(
                db,
                agency_id,
                rule,
                "skipped_missing_contact",
                f"Skipped WhatsApp automation: no phone number for {lead_name}.",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
            return
        conn = get_connection_record(db, agency_id, "whatsapp")
        if not rule.require_rep_review and (not conn or conn.status != "connected"):
            _record_log(
                db,
                agency_id,
                rule,
                "skipped_not_connected",
                "Skipped WhatsApp automation: WhatsApp integration is not connected.",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
            return

        tpl = (
            db.query(CommunicationTemplate)
            .filter(CommunicationTemplate.id == rule.template_id)
            .first()
            if rule.template_id
            else None
        )
        req = SendWhatsAppRequest(
            lead_id=lead.id,
            to_phone=phone,
            message_type="template",
            template_id=tpl.id if tpl else None,
            template_name=(tpl.provider_template_name or tpl.name) if tpl else "propnexa_welcome",
            property_id=property_id,
            idempotency_key=idempotency_key,
        )
        try:
            msg_res = send_whatsapp_message(
                db=db,
                agency_id=agency_id,
                payload=req,
                current_user_id=lead.assigned_rep_id,
                http_client=http_client,
                status_override="pending_review" if rule.require_rep_review else None,
                context_extra=context_extra,
            )
            if rule.require_rep_review:
                db.add(
                    Notification(
                        agency_id=agency_id,
                        user_id=lead.assigned_rep_id,
                        title=f"Review Automated WhatsApp: {lead_name}",
                        message="Draft awaits your approval in Communication Center.",
                        category="automation",
                        priority="medium",
                        link_url="/communications",
                    )
                )
            _record_log(
                db,
                agency_id,
                rule,
                "queued_review" if rule.require_rep_review else "executed",
                f"WhatsApp automation status: {msg_res.status}",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                communication_message_id=msg_res.id,
                idempotency_key=idempotency_key,
            )
        except Exception as exc:
            _record_log(
                db,
                agency_id,
                rule,
                "failed",
                str(exc),
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
        return

    if rule.channel == "email":
        if not lead.email_opt_in:
            _record_log(
                db,
                agency_id,
                rule,
                "skipped_opt_out",
                f"Skipped Email automation: buyer {lead_name} has not opted in.",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
            return
        if not lead.email:
            _record_log(
                db,
                agency_id,
                rule,
                "skipped_missing_contact",
                f"Skipped Email automation: no email address for {lead_name}.",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
            return
        conn = get_connection_record(db, agency_id, "email")
        if not rule.require_rep_review and (not conn or conn.status != "connected"):
            _record_log(
                db,
                agency_id,
                rule,
                "skipped_not_connected",
                "Skipped Email automation: Email integration is not connected.",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )
            return

        tpl = (
            db.query(CommunicationTemplate)
            .filter(CommunicationTemplate.id == rule.template_id)
            .first()
            if rule.template_id
            else None
        )
        req = SendEmailRequest(
            lead_id=lead.id,
            to_email=lead.email,
            subject=tpl.subject if tpl and tpl.subject else f"PropNexa Update for {lead_name}",
            body=tpl.body if tpl else f"Hello {lead_name}, thank you for connecting with PropNexa.",
            template_id=tpl.id if tpl else None,
            property_id=property_id,
            idempotency_key=idempotency_key,
        )
        try:
            msg_res = send_email_message(
                db=db,
                agency_id=agency_id,
                payload=req,
                current_user_id=lead.assigned_rep_id,
                http_client=http_client,
                status_override="pending_review" if rule.require_rep_review else None,
                context_extra=context_extra,
            )
            if rule.require_rep_review:
                db.add(
                    Notification(
                        agency_id=agency_id,
                        user_id=lead.assigned_rep_id,
                        title=f"Review Automated Email: {lead_name}",
                        message="Draft awaits your approval in Communication Center.",
                        category="automation",
                        priority="medium",
                        link_url="/communications",
                    )
                )
            _record_log(
                db,
                agency_id,
                rule,
                "queued_review" if rule.require_rep_review else "executed",
                f"Email automation status: {msg_res.status}",
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                communication_message_id=msg_res.id,
                idempotency_key=idempotency_key,
            )
        except Exception as exc:
            _record_log(
                db,
                agency_id,
                rule,
                "failed",
                str(exc),
                lead_id=lead.id,
                appointment_id=appointment_id,
                followup_id=followup_id,
                idempotency_key=idempotency_key,
            )


def _enabled_rules_for_event(
    db: Session, agency_id: int, trigger_event: str
) -> List[AutomationRule]:
    ensure_default_rules(db, agency_id)
    return (
        db.query(AutomationRule)
        .filter(
            AutomationRule.agency_id == agency_id,
            AutomationRule.trigger_event == trigger_event,
            AutomationRule.is_enabled == True,
        )
        .all()
    )


def trigger_lead_created(
    db: Session, agency_id: int, lead_id: int, http_client: Optional[httpx.Client] = None
) -> None:
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        return
    for rule in _enabled_rules_for_event(db, agency_id, "lead_created"):
        _execute_rule_for_lead(
            db=db,
            agency_id=agency_id,
            rule=rule,
            lead=lead,
            idempotency_key=f"auto_rule_{rule.id}_lead_{lead.id}_created",
            http_client=http_client,
        )


def trigger_high_priority_lead(
    db: Session, agency_id: int, lead_id: int, http_client: Optional[httpx.Client] = None
) -> None:
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        return
    if (lead.lead_temperature or "").lower() != "hot" and (lead.lead_score or 0) < 75:
        return
    for rule in _enabled_rules_for_event(db, agency_id, "high_priority_lead"):
        _execute_rule_for_lead(
            db=db,
            agency_id=agency_id,
            rule=rule,
            lead=lead,
            idempotency_key=f"auto_rule_{rule.id}_lead_{lead.id}_hot",
            http_client=http_client,
        )


def trigger_appointment_event(
    db: Session,
    agency_id: int,
    appointment_id: int,
    event_type: str,
    http_client: Optional[httpx.Client] = None,
) -> None:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.agency_id == agency_id)
        .first()
    )
    if not appt:
        return
    lead = db.query(Lead).filter(Lead.id == appt.lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        return

    rules = _enabled_rules_for_event(db, agency_id, event_type)
    if event_type == "appointment_cancelled" and not rules:
        rules = _enabled_rules_for_event(db, agency_id, "appointment_rescheduled")

    extra = {
        "scheduled_date": appt.scheduled_date,
        "scheduled_time": appt.scheduled_time,
        "status_label": appt.status,
    }
    for rule in rules:
        _execute_rule_for_lead(
            db=db,
            agency_id=agency_id,
            rule=rule,
            lead=lead,
            idempotency_key=f"auto_rule_{rule.id}_appt_{appt.id}_{event_type}_{appt.scheduled_date}_{appt.scheduled_time}",
            appointment_id=appt.id,
            property_id=appt.property_id,
            context_extra=extra,
            http_client=http_client,
        )


def trigger_followup_event(
    db: Session,
    agency_id: int,
    followup_id: int,
    event_type: str = "followup_created",
    http_client: Optional[httpx.Client] = None,
) -> None:
    fu = (
        db.query(FollowUp)
        .filter(FollowUp.id == followup_id, FollowUp.agency_id == agency_id)
        .first()
    )
    if not fu:
        return
    lead = db.query(Lead).filter(Lead.id == fu.lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        return

    extra = {
        "scheduled_date": fu.scheduled_date,
        "scheduled_time": fu.scheduled_time,
    }
    for rule in _enabled_rules_for_event(db, agency_id, event_type):
        _execute_rule_for_lead(
            db=db,
            agency_id=agency_id,
            rule=rule,
            lead=lead,
            idempotency_key=f"auto_rule_{rule.id}_fu_{fu.id}_{event_type}",
            followup_id=fu.id,
            context_extra=extra,
            http_client=http_client,
        )


def run_scheduled_automation_checks(
    db: Session, agency_id: int, http_client: Optional[httpx.Client] = None
) -> Dict[str, int]:
    today_str = date.today().isoformat()
    overdue_fus = (
        db.query(FollowUp)
        .filter(
            FollowUp.agency_id == agency_id,
            FollowUp.status == "pending",
            FollowUp.scheduled_date < today_str,
        )
        .limit(50)
        .all()
    )
    overdue_count = 0
    for fu in overdue_fus:
        trigger_followup_event(
            db=db,
            agency_id=agency_id,
            followup_id=fu.id,
            event_type="followup_overdue",
            http_client=http_client,
        )
        overdue_count += 1

    cutoff = _utcnow() - timedelta(days=7)
    inactive_leads = (
        db.query(Lead)
        .filter(
            Lead.agency_id == agency_id,
            Lead.lead_status.notin_(["converted", "lost"]),
            Lead.updated_at <= cutoff,
        )
        .limit(30)
        .all()
    )
    inactive_rules = _enabled_rules_for_event(db, agency_id, "inactive_lead")
    inactive_count = 0
    for lead in inactive_leads:
        for rule in inactive_rules:
            _execute_rule_for_lead(
                db=db,
                agency_id=agency_id,
                rule=rule,
                lead=lead,
                idempotency_key=f"auto_rule_{rule.id}_lead_{lead.id}_inactive_{today_str}",
                http_client=http_client,
            )
            inactive_count += 1

    return {"overdue_checked": overdue_count, "inactive_checked": inactive_count}
