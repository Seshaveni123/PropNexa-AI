from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.gemini_client import GeminiClientWrapper
from app.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.analytics import (
    AIInsightsRequest,
    AIInsightsResponse,
    AdvancedAnalyticsOverviewResponse,
    ConversionAnalyticsResponse,
    LeadSourceAnalyticsResponse,
    PropertyDemandResponse,
    RepPerformanceResponse,
    RevenueForecastResponse,
    SalesFunnelResponse,
)
from app.schemas.auth import UserResponse
from app.services import analytics_service, auth_service

analytics_router = APIRouter(prefix="/api/analytics", tags=["Business Analytics & BI"])


@analytics_router.get("/overview", response_model=AdvancedAnalyticsOverviewResponse)
def get_analytics_overview(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    lead_source: Optional[str] = Query(default=None),
    rep_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> AdvancedAnalyticsOverviewResponse:
    """Real database-derived executive overview with optional date, city, source, and rep filters."""
    return analytics_service.get_advanced_overview(
        db=db,
        agency_id=current_user.agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        lead_source=lead_source,
        rep_id=rep_id,
        user_role=current_user.role,
        user_id=current_user.id,
    )


@analytics_router.get("/sales-funnel", response_model=SalesFunnelResponse)
def get_sales_funnel(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    lead_source: Optional[str] = Query(default=None),
    rep_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> SalesFunnelResponse:
    """Sales funnel progression, drop-off, stage durations, and monthly/weekly trends."""
    agency_id = current_user.agency_id or 1
    effective_rep = current_user.id if current_user.role == "sales_rep" else rep_id
    return analytics_service.get_sales_funnel(
        db=db,
        agency_id=agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        lead_source=lead_source,
        rep_id=effective_rep,
    )


@analytics_router.get("/conversions", response_model=ConversionAnalyticsResponse)
def get_conversion_analytics(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    lead_source: Optional[str] = Query(default=None),
    rep_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> ConversionAnalyticsResponse:
    """Conversion rate trends and time-to-conversion metrics."""
    agency_id = current_user.agency_id or 1
    effective_rep = current_user.id if current_user.role == "sales_rep" else rep_id
    return analytics_service.get_conversion_analytics(
        db=db,
        agency_id=agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        lead_source=lead_source,
        rep_id=effective_rep,
    )


@analytics_router.get("/lead-sources", response_model=LeadSourceAnalyticsResponse)
def get_lead_sources_analytics(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    rep_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> LeadSourceAnalyticsResponse:
    """Lead acquisition channels and conversion performance breakdown."""
    agency_id = current_user.agency_id or 1
    effective_rep = current_user.id if current_user.role == "sales_rep" else rep_id
    return analytics_service.get_lead_source_analytics(
        db=db,
        agency_id=agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        rep_id=effective_rep,
    )


@analytics_router.get("/representatives", response_model=RepPerformanceResponse)
def get_representatives_analytics(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    rep_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> RepPerformanceResponse:
    """Sales representative KPIs with strict RBAC (reps see self; managers/admins see agency team)."""
    agency_id = current_user.agency_id or 1
    return analytics_service.get_representative_performance(
        db=db,
        agency_id=agency_id,
        user_role=current_user.role,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        target_rep_id=rep_id,
    )


@analytics_router.get("/property-demand", response_model=PropertyDemandResponse)
def get_property_demand_analytics(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    locality: Optional[str] = Query(default=None),
    property_type: Optional[str] = Query(default=None),
    min_budget: Optional[float] = Query(default=None, ge=0),
    max_budget: Optional[float] = Query(default=None, ge=0),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> PropertyDemandResponse:
    """Internal buyer demand intelligence across cities, localities, BHKs, and inventory gaps."""
    agency_id = current_user.agency_id or 1
    return analytics_service.get_property_demand(
        db=db,
        agency_id=agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        locality=locality,
        property_type=property_type,
        min_budget=min_budget,
        max_budget=max_budget,
    )


@analytics_router.get("/revenue-forecast", response_model=RevenueForecastResponse)
def get_revenue_forecast_analytics(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    rep_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> RevenueForecastResponse:
    """Pipeline valuation, confirmed deal values, and weighted conversion forecasts."""
    agency_id = current_user.agency_id or 1
    effective_rep = current_user.id if current_user.role == "sales_rep" else rep_id
    return analytics_service.get_revenue_forecast(
        db=db,
        agency_id=agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        rep_id=effective_rep,
    )


@analytics_router.post("/ai-insights", response_model=AIInsightsResponse)
def generate_ai_business_insights(
    payload: AIInsightsRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> AIInsightsResponse:
    """Answer natural-language executive & sales intelligence questions grounded in real analytics."""
    agency_id = current_user.agency_id or 1
    gemini_client = GeminiClientWrapper(settings=settings)
    return analytics_service.generate_ai_insights(
        db=db,
        agency_id=agency_id,
        user_role=current_user.role,
        user_id=current_user.id,
        question=payload.question,
        gemini_client=gemini_client,
        start_date=payload.start_date,
        end_date=payload.end_date,
        city=payload.city,
        lead_source=payload.lead_source,
        rep_id=payload.rep_id,
    )
