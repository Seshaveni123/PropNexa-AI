from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.intelligence import (
    LeadIntelligenceListResponse,
    LeadIntelligenceResponse,
    LeadScoreHistoryItem,
)
from app.services import auth_service, intelligence_service

intelligence_router = APIRouter(prefix="/api/intelligence", tags=["Lead Intelligence"])


@intelligence_router.get("/leads", response_model=LeadIntelligenceListResponse)
def list_leads_intelligence(
    segment: Optional[str] = Query(
        default="all",
        pattern="^(all|high_priority|declining_engagement|needs_followup|upcoming_visits|inactive)$",
    ),
    temperature: Optional[str] = Query(default=None, max_length=20),
    status: Optional[str] = Query(default=None, max_length=40),
    city: Optional[str] = Query(default=None, max_length=100),
    assigned_rep_id: Optional[int] = Query(default=None),
    sort_by: str = Query(
        default="score",
        pattern="^(score|conversion_probability|inactivity)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> LeadIntelligenceListResponse:
    """List agency leads with real-time AI scoring, conversion estimates, and priority segments."""
    agency_id = current_user.agency_id or 1
    return intelligence_service.list_leads_intelligence(
        db=db,
        agency_id=agency_id,
        segment=segment,
        temperature=temperature,
        status_filter=status,
        city=city,
        assigned_rep_id=assigned_rep_id,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@intelligence_router.get("/leads/{lead_id}", response_model=LeadIntelligenceResponse)
def get_lead_intelligence(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> LeadIntelligenceResponse:
    """Return full AI scoring breakdown, factors, missing info, and conversion prediction for a lead."""
    agency_id = current_user.agency_id or 1
    return intelligence_service.get_lead_intelligence(db=db, agency_id=agency_id, lead_id=lead_id)


@intelligence_router.get(
    "/leads/{lead_id}/score-history",
    response_model=List[LeadScoreHistoryItem],
)
def get_lead_score_history(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> List[LeadScoreHistoryItem]:
    """Return chronological score snapshots and explanations for a specific lead."""
    agency_id = current_user.agency_id or 1
    return intelligence_service.get_lead_score_history(db=db, agency_id=agency_id, lead_id=lead_id)


@intelligence_router.post("/leads/{lead_id}/recalculate", response_model=LeadIntelligenceResponse)
def recalculate_lead_score(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> LeadIntelligenceResponse:
    """Force recalculation of a lead's intelligence score and store a snapshot in score history."""
    agency_id = current_user.agency_id or 1
    return intelligence_service.recalculate_lead_intelligence(
        db=db,
        agency_id=agency_id,
        lead_id=lead_id,
        trigger_event="manual_recalculation",
        force_record=True,
    )
