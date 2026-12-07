from typing import Any, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.lead import (
    LeadActivityCreate,
    LeadActivityResponse,
    LeadAssignRequest,
    LeadCreate,
    LeadDetailsResponse,
    LeadListResponse,
    LeadResponse,
    LeadStatusUpdate,
    LeadSummaryResponse,
    LeadUpdate,
)
from app.schemas.property import LeadPropertyMatchesResponse
from app.services import auth_service, lead_service, matching_service

lead_router = APIRouter(prefix="/api/leads", tags=["Leads & CRM"])


@lead_router.get("/summary", response_model=LeadSummaryResponse)
def get_leads_summary(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadSummaryResponse:
    """Return aggregated CRM metrics strictly scoped to the user's agency."""
    return lead_service.get_lead_summary(db, current_user.agency_id)


@lead_router.post(
    "/demo/seed",
    response_model=List[LeadResponse],
    status_code=status.HTTP_201_CREATED,
)
def seed_demo_leads(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> List[LeadResponse]:
    """Seed 6 demonstration real estate buyer leads with is_demo=True."""
    return lead_service.seed_demo_leads(db, current_user.agency_id, current_user.id)


@lead_router.post(
    "",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadResponse:
    """Create a new buyer lead for the current agency."""
    return lead_service.create_lead(
        db=db,
        agency_id=current_user.agency_id,
        payload=payload,
        current_user_id=current_user.id,
    )


@lead_router.get("", response_model=Union[LeadListResponse, List[LeadResponse]])
def list_leads(
    search: Optional[str] = Query(default=None, max_length=160),
    status: Optional[str] = Query(default=None, max_length=40),
    temperature: Optional[str] = Query(default=None, max_length=20),
    property_type: Optional[str] = Query(default=None, max_length=60),
    bhk: Optional[str] = Query(default=None, max_length=24),
    city: Optional[str] = Query(default=None, max_length=100),
    source: Optional[str] = Query(default=None, max_length=50),
    assigned_rep_id: Optional[int] = Query(default=None),
    min_budget: Optional[float] = Query(default=None, ge=0),
    max_budget: Optional[float] = Query(default=None, ge=0),
    is_demo: Optional[bool] = Query(default=None),
    sort_by: str = Query(
        default="created_at",
        pattern="^(created_at|updated_at|budget_max|lead_score|full_name)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: Optional[int] = Query(default=None, ge=1, le=100),
    paginated: Optional[bool] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> Any:
    """List buyer leads with search, filters, pagination, and sorting."""
    # If paginated is requested or page is specified, return LeadListResponse
    p_page = page if page is not None else (1 if paginated else None)
    p_page_size = page_size if page_size is not None else (12 if paginated or page is not None else None)

    return lead_service.list_leads(
        db=db,
        agency_id=current_user.agency_id,
        search=search,
        status_filter=status,
        temperature_filter=temperature,
        property_type=property_type,
        bhk=bhk,
        city=city,
        source=source,
        assigned_rep_id=assigned_rep_id,
        min_budget=min_budget,
        max_budget=max_budget,
        is_demo=is_demo,
        sort_by=sort_by,
        sort_order=sort_order,
        page=p_page,
        page_size=p_page_size,
    )


@lead_router.get("/{lead_id}", response_model=LeadResponse)
def get_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadResponse:
    """Fetch single lead by ID, enforcing tenant isolation."""
    lead = (
        db.query(lead_service.Lead)
        .filter(
            lead_service.Lead.id == lead_id,
            lead_service.Lead.agency_id == current_user.agency_id,
        )
        .first()
    )
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )
    return lead_service.lead_to_response(lead)


@lead_router.get("/{lead_id}/details", response_model=LeadDetailsResponse)
def get_lead_details(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadDetailsResponse:
    """360-degree buyer lead profile with activity history, appointments, and summaries."""
    details = lead_service.get_lead_details(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
    )
    if not details:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )
    return details


@lead_router.put("/{lead_id}", response_model=LeadResponse)
@lead_router.patch("/{lead_id}", response_model=LeadResponse)
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadResponse:
    """Update lead details."""
    updated = lead_service.update_lead(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        payload=payload,
        current_user_id=current_user.id,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )
    return updated


@lead_router.patch("/{lead_id}/status", response_model=LeadResponse)
def update_lead_status(
    lead_id: int,
    payload: LeadStatusUpdate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadResponse:
    """Quickly update lead stage / status."""
    return lead_service.update_lead_status(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        new_status=payload.lead_status,
        current_user_id=current_user.id,
        notes=payload.notes,
    )


@lead_router.patch("/{lead_id}/assign", response_model=LeadResponse)
def assign_lead(
    lead_id: int,
    payload: LeadAssignRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> LeadResponse:
    """Assign or re-assign lead to a sales representative in the same agency."""
    return lead_service.assign_lead_rep(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        assigned_rep_id=payload.assigned_rep_id,
        current_user_id=current_user.id,
        notes=payload.notes,
    )


@lead_router.post(
    "/{lead_id}/activities",
    response_model=LeadActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_lead_activity(
    lead_id: int,
    payload: LeadActivityCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadActivityResponse:
    """Manually add an activity or note to a lead's timeline."""
    return lead_service.add_lead_note_activity(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        note=f"{payload.title}: {payload.description or ''}".strip(),
        current_user_id=current_user.id,
    )


@lead_router.delete("/{lead_id}", status_code=status.HTTP_200_OK)
def delete_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> dict:
    """Delete a lead permanently (Admin / Sales Manager only)."""
    deleted = lead_service.delete_lead(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )
    return {"success": True, "message": f"Lead #{lead_id} deleted successfully."}


@lead_router.get("/{lead_id}/property-matches", response_model=LeadPropertyMatchesResponse)
def get_lead_property_matches(
    lead_id: int,
    min_score: int = Query(default=0, ge=0, le=100),
    limit: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadPropertyMatchesResponse:
    """Evaluate and recommend available properties for a buyer lead based on budget, BHK, type, and location."""
    return matching_service.find_property_matches_for_lead(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        min_score=min_score,
        limit=limit,
    )


@lead_router.post("/{lead_id}/property-matches/refresh", response_model=LeadPropertyMatchesResponse)
def refresh_lead_property_matches(
    lead_id: int,
    min_score: int = Query(default=0, ge=0, le=100),
    limit: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> LeadPropertyMatchesResponse:
    """Recalculate property recommendations for a buyer lead and log an activity event."""
    matches = matching_service.find_property_matches_for_lead(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        min_score=min_score,
        limit=limit,
    )

    # Log recommendation refresh activity event
    lead_service.record_activity(
        db=db,
        agency_id=current_user.agency_id,
        lead_id=lead_id,
        activity_type="recommendation_refreshed",
        title="Property Matches Refreshed",
        description=f"AI matching engine evaluated {matches.total_evaluated} properties and identified {matches.matched_count} matching opportunities.",
        user_id=current_user.id,
        details={"matched_count": matches.matched_count, "top_score": matches.matches[0].match_score if matches.matches else 0},
    )
    db.commit()

    return matches
