from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.integration import (
    AutomationExecutionLogResponse,
    AutomationRuleCreate,
    AutomationRuleResponse,
    AutomationRuleUpdate,
    BackgroundJobResponse,
)
from app.services import auth_service, automation_service, calendar_sync_service, communication_service, job_service

automation_router = APIRouter(prefix="/api/automation", tags=["Automation Workflows"])


class ToggleAutomationRuleRequest(BaseModel):
    is_enabled: bool


@automation_router.get("/rules", response_model=List[AutomationRuleResponse])
def list_rules(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> List[AutomationRuleResponse]:
    return automation_service.list_rules(db=db, agency_id=current_user.agency_id)


@automation_router.post("/rules", response_model=AutomationRuleResponse)
def create_rule(
    payload: AutomationRuleCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> AutomationRuleResponse:
    return automation_service.create_rule(
        db=db, agency_id=current_user.agency_id, payload=payload
    )


@automation_router.put("/rules/{rule_id}", response_model=AutomationRuleResponse)
def update_rule(
    rule_id: int,
    payload: AutomationRuleUpdate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> AutomationRuleResponse:
    return automation_service.update_rule(
        db=db, agency_id=current_user.agency_id, rule_id=rule_id, payload=payload
    )


@automation_router.patch("/rules/{rule_id}/toggle", response_model=AutomationRuleResponse)
def toggle_rule(
    rule_id: int,
    payload: ToggleAutomationRuleRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> AutomationRuleResponse:
    return automation_service.toggle_rule(
        db=db,
        agency_id=current_user.agency_id,
        rule_id=rule_id,
        is_enabled=payload.is_enabled,
    )


@automation_router.get("/history", response_model=List[AutomationExecutionLogResponse])
def list_history(
    rule_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> List[AutomationExecutionLogResponse]:
    return automation_service.list_execution_logs(
        db=db, agency_id=current_user.agency_id, rule_id=rule_id, limit=limit
    )


@automation_router.get("/jobs", response_model=List[BackgroundJobResponse])
def list_background_jobs(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> List[BackgroundJobResponse]:
    jobs = job_service.list_jobs(db=db, agency_id=current_user.agency_id, status_filter=status)
    return [
        BackgroundJobResponse(
            id=j.id,
            agency_id=j.agency_id,
            job_type=j.job_type,
            status=j.status,
            attempts=j.attempts,
            max_attempts=j.max_attempts,
            last_error=j.last_error,
            next_run_at=j.next_run_at,
            created_at=j.created_at,
        )
        for j in jobs
    ]


@automation_router.post("/run-checks")
def run_checks_and_jobs(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> Dict[str, Any]:
    checks = automation_service.run_scheduled_automation_checks(
        db=db, agency_id=current_user.agency_id
    )

    def _retry_comm(job_db: Session, payload: Dict[str, Any]) -> None:
        msg_id = int(payload["message_id"])
        communication_service.retry_or_approve_message(
            db=job_db, agency_id=current_user.agency_id, message_id=msg_id
        )

    def _sync_cal(job_db: Session, payload: Dict[str, Any]) -> None:
        appt_id = int(payload["appointment_id"])
        cal_id = payload.get("calendar_id")
        res = calendar_sync_service.sync_appointment_to_google(
            db=job_db,
            agency_id=current_user.agency_id,
            appointment_id=appt_id,
            calendar_id=cal_id,
        )
        if not res.get("synced") and not res.get("skipped"):
            raise RuntimeError(res.get("error") or "Calendar sync failed")

    job_stats = job_service.process_pending_jobs(
        db=db,
        agency_id=current_user.agency_id,
        handlers={
            "retry_communication": _retry_comm,
            "sync_calendar_event": _sync_cal,
        },
    )
    return {**checks, **job_stats}
