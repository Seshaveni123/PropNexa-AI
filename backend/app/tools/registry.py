from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional

from google.genai import types
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.rag.vector_store import FAISSVectorStore
from app.services import appointment_service, crm_service, followup_service, summary_service
from app.schemas.followup import FollowUpCreate
from app.services.appointment_service import (
    AppointmentConflictError,
    AppointmentValidationError,
)
from app.services.conversation_manager import ConversationManager
from app.services.date_service import SchedulingDateError, resolve_scheduling_date
from app.services.qualification_service import score_lead_profile
from app.services.sentiment_service import analyze_customer_text


def _safe_amenities(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def get_gemini_tool_declarations() -> List[types.Tool]:
    """Return Gemini FunctionDeclarations for real estate domain and consultative sales."""
    declarations = [
        types.FunctionDeclaration(
            name="search_properties",
            description="Search verified and demo real estate inventory in agency catalog by query, location, BHK, price range, and type.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(type=types.Type.STRING, description="Keyword search in title, project, developer, locality"),
                    "city": types.Schema(type=types.Type.STRING, description="City name (e.g. Bengaluru, Mumbai)"),
                    "locality": types.Schema(type=types.Type.STRING, description="Locality or neighbourhood (e.g. Whitefield, Bandra West)"),
                    "property_type": types.Schema(type=types.Type.STRING, description="Property type (Apartment, Villa, Independent House, Plot, Commercial)"),
                    "bhk": types.Schema(type=types.Type.STRING, description="BHK configuration (e.g. 2 BHK, 3 BHK, 4 BHK)"),
                    "min_price": types.Schema(type=types.Type.NUMBER, description="Minimum price in INR"),
                    "max_price": types.Schema(type=types.Type.NUMBER, description="Maximum price in INR"),
                    "possession_status": types.Schema(type=types.Type.STRING, description="Ready to Move or Under Construction"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_property_details",
            description="Retrieve complete specifications, pricing, RERA number, amenities, and developer info for a property by its ID.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "property_id": types.Schema(type=types.Type.INTEGER, description="Unique ID of the property listing"),
                },
                required=["property_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="find_similar_properties",
            description="Find comparable properties in the agency catalog matching a target property's BHK, locality, and price range.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "property_id": types.Schema(type=types.Type.INTEGER, description="Property ID to find comparable alternatives for"),
                },
                required=["property_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_buyer_recommendations",
            description="Calculate and retrieve top AI-matched property recommendations for a buyer lead based on budget, BHK, location, and area preferences.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "lead_id": types.Schema(type=types.Type.INTEGER, description="Lead ID to compute property matches for (optional if lead is active in session)"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="compare_properties",
            description="Compare multiple properties side-by-side on price, area, price/sqft, amenities, furnishing, and possession status.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "property_ids": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.INTEGER),
                        description="List of 2 or more property IDs to compare",
                    ),
                },
                required=["property_ids"],
            ),
        ),
        types.FunctionDeclaration(
            name="save_or_update_buyer_lead",
            description="Save or update buyer contact information and property preferences into CRM with qualification scoring and timeline activity logging.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "full_name": types.Schema(type=types.Type.STRING, description="Buyer full name"),
                    "phone": types.Schema(type=types.Type.STRING, description="Buyer phone number"),
                    "email": types.Schema(type=types.Type.STRING, description="Buyer email address"),
                    "budget_min": types.Schema(type=types.Type.NUMBER, description="Minimum budget in INR"),
                    "budget_max": types.Schema(type=types.Type.NUMBER, description="Maximum budget in INR"),
                    "preferred_city": types.Schema(type=types.Type.STRING, description="Preferred city"),
                    "preferred_locality": types.Schema(type=types.Type.STRING, description="Preferred locality"),
                    "preferred_property_type": types.Schema(type=types.Type.STRING, description="Preferred property type"),
                    "preferred_bhk": types.Schema(type=types.Type.STRING, description="Preferred BHK configuration"),
                    "preferred_area_min": types.Schema(type=types.Type.NUMBER, description="Minimum area in sq.ft"),
                    "preferred_area_max": types.Schema(type=types.Type.NUMBER, description="Maximum area in sq.ft"),
                    "purpose": types.Schema(type=types.Type.STRING, description="Purchase intent: buy (end-use) or invest"),
                    "notes": types.Schema(type=types.Type.STRING, description="Specific requirements or stated preferences"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="search_knowledge_base",
            description="Search indexed agency real estate documents (brochures, price sheets, payment plans, RERA approvals, locality guides, and FAQs) to ground factual answers.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(type=types.Type.STRING, description="Semantic search query"),
                },
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_customer_context",
            description="Retrieve remembered buyer details, budget, preferences, and linked lead for the current conversation session.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={},
            ),
        ),
        types.FunctionDeclaration(
            name="check_available_slots",
            description="Check non-conflicting appointment dates and times for scheduling property walkthroughs or site visits.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "date": types.Schema(type=types.Type.STRING, description="Target date in YYYY-MM-DD format"),
                },
                required=["date"],
            ),
        ),
        types.FunctionDeclaration(
            name="book_appointment",
            description="Book a confirmed site visit or consultation slot in SQLite ONLY after explicit customer confirmation.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "date": types.Schema(type=types.Type.STRING, description="Confirmed date YYYY-MM-DD"),
                    "time": types.Schema(type=types.Type.STRING, description="Confirmed time HH:MM"),
                    "topic": types.Schema(type=types.Type.STRING, description="Site visit topic or property name"),
                },
                required=["date", "time"],
            ),
        ),
        types.FunctionDeclaration(
            name="save_lead_to_crm",
            description="Backward-compatible helper to persist prospect contact details into CRM.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "name": types.Schema(type=types.Type.STRING, description="Prospect full name"),
                    "email": types.Schema(type=types.Type.STRING, description="Prospect email address"),
                    "phone": types.Schema(type=types.Type.STRING, description="Prospect phone number"),
                    "company": types.Schema(type=types.Type.STRING, description="Company name"),
                    "budget": types.Schema(type=types.Type.STRING, description="Stated budget"),
                    "requirements": types.Schema(type=types.Type.STRING, description="Prospect requirements summary"),
                    "timeline": types.Schema(type=types.Type.STRING, description="Target purchase timeline"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="qualify_lead",
            description="Evaluate and score the prospect as HOT, WARM, or COLD using qualification rules.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={},
            ),
        ),
        types.FunctionDeclaration(
            name="analyze_sentiment",
            description="Analyze text-based customer sentiment, objections, purchase interest, and urgency from the conversation.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "utterance": types.Schema(type=types.Type.STRING, description="Latest customer statement"),
                },
                required=["utterance"],
            ),
        ),
        types.FunctionDeclaration(
            name="generate_call_summary",
            description="Generate and persist a structured call summary for the current sales session.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "next_action": types.Schema(type=types.Type.STRING, description="Recommended follow-up step"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="create_followup",
            description="Create a persistent follow-up task assigned to a sales representative.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "title": types.Schema(type=types.Type.STRING, description="Follow-up task title or action required"),
                    "date": types.Schema(type=types.Type.STRING, description="Scheduled date in YYYY-MM-DD or natural phrase like 'tomorrow'"),
                    "time": types.Schema(type=types.Type.STRING, description="Scheduled time in HH:MM format (default: 10:00)"),
                    "followup_type": types.Schema(type=types.Type.STRING, description="Type: call, whatsapp, email, meeting, site_visit, or general"),
                    "priority": types.Schema(type=types.Type.STRING, description="Priority: low, medium, high, urgent"),
                    "description": types.Schema(type=types.Type.STRING, description="Detailed notes or briefing for the representative"),
                    "lead_id": types.Schema(type=types.Type.INTEGER, description="Optional lead ID (defaults to active session lead)"),
                },
                required=["title", "date"],
            ),
        ),
        types.FunctionDeclaration(
            name="list_pending_followups",
            description="List active pending follow-up tasks for the agency or a specific buyer lead.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "date": types.Schema(type=types.Type.STRING, description="Filter: 'today', 'upcoming', 'overdue', or specific YYYY-MM-DD"),
                    "lead_id": types.Schema(type=types.Type.INTEGER, description="Optional lead ID filter"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="check_representative_availability",
            description="Check a sales representative's schedule and available booking slots for a target date.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "rep_id": types.Schema(type=types.Type.INTEGER, description="Sales representative user ID"),
                    "date": types.Schema(type=types.Type.STRING, description="Target date in YYYY-MM-DD format"),
                },
                required=["rep_id", "date"],
            ),
        ),
        types.FunctionDeclaration(
            name="schedule_site_visit",
            description="Schedule an in-person property site visit with conflict checking and confirmation.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "date": types.Schema(type=types.Type.STRING, description="Date in YYYY-MM-DD or natural phrase like 'tomorrow'"),
                    "time": types.Schema(type=types.Type.STRING, description="Time in HH:MM format"),
                    "property_id": types.Schema(type=types.Type.INTEGER, description="ID of property to visit"),
                    "location": types.Schema(type=types.Type.STRING, description="Meeting location or project site address"),
                    "notes": types.Schema(type=types.Type.STRING, description="Special instructions or customer preferences"),
                    "lead_id": types.Schema(type=types.Type.INTEGER, description="Optional lead ID (defaults to active session lead)"),
                },
                required=["date", "time"],
            ),
        ),
        types.FunctionDeclaration(
            name="reschedule_appointment",
            description="Reschedule an existing site visit or appointment to a new date and time.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "appointment_id": types.Schema(type=types.Type.INTEGER, description="ID of appointment to reschedule"),
                    "new_date": types.Schema(type=types.Type.STRING, description="New date in YYYY-MM-DD"),
                    "new_time": types.Schema(type=types.Type.STRING, description="New time in HH:MM"),
                    "reason": types.Schema(type=types.Type.STRING, description="Reason for rescheduling"),
                },
                required=["appointment_id", "new_date", "new_time"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_upcoming_appointments",
            description="Retrieve upcoming scheduled appointments and property site visits.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "date": types.Schema(type=types.Type.STRING, description="Filter: 'today', 'upcoming', or specific YYYY-MM-DD"),
                    "lead_id": types.Schema(type=types.Type.INTEGER, description="Optional lead ID filter"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_sales_overview_analytics",
            description="Retrieve verified real estate sales overview KPIs, conversion rate, pipeline value estimates, and overdue follow-up counts for the agency.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "start_date": types.Schema(type=types.Type.STRING, description="Optional start date YYYY-MM-DD"),
                    "end_date": types.Schema(type=types.Type.STRING, description="Optional end date YYYY-MM-DD"),
                    "city": types.Schema(type=types.Type.STRING, description="Optional city filter"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_priority_leads_intelligence",
            description="Retrieve scored buyer leads filtered by intelligence segment (high_priority, declining_engagement, needs_followup, upcoming_visits, inactive) with conversion probability and next actions.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "segment": types.Schema(type=types.Type.STRING, description="Segment: all, high_priority, declining_engagement, needs_followup, upcoming_visits, or inactive"),
                    "limit": types.Schema(type=types.Type.INTEGER, description="Max leads to return (default 8)"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_representative_performance_analytics",
            description="Retrieve sales representative performance metrics (leads assigned, follow-ups completed, overdue follow-ups, site visits, conversions) respecting user RBAC.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "start_date": types.Schema(type=types.Type.STRING, description="Optional start date YYYY-MM-DD"),
                    "end_date": types.Schema(type=types.Type.STRING, description="Optional end date YYYY-MM-DD"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_property_demand_analytics",
            description="Analyze internal buyer demand patterns by city, locality, property type, BHK, and high-interest properties.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "city": types.Schema(type=types.Type.STRING, description="Optional city filter"),
                    "property_type": types.Schema(type=types.Type.STRING, description="Optional property type filter"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_sales_funnel_and_forecast",
            description="Retrieve sales funnel stage counts, drop-off bottlenecks, conversion trends, and weighted pipeline revenue forecast estimates.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "start_date": types.Schema(type=types.Type.STRING, description="Optional start date YYYY-MM-DD"),
                    "end_date": types.Schema(type=types.Type.STRING, description="Optional end date YYYY-MM-DD"),
                },
            ),
        ),
    ]
    return [types.Tool(function_declarations=declarations)]


class AgentToolDispatcher:
    """Executes deterministic Python tool functions requested by the Gemini agent."""

    def __init__(
        self,
        conversation_manager: ConversationManager,
        vector_store: Optional[FAISSVectorStore] = None,
        rag_top_k: int = 4,
        timezone_name: str = "Asia/Kolkata",
        agency_id: int = 1,
        user_role: str = "admin",
        user_id: Optional[int] = None,
    ):
        self.conversation_manager = conversation_manager
        self.vector_store = vector_store
        self.rag_top_k = rag_top_k
        self.timezone_name = timezone_name
        self.agency_id = agency_id
        self.user_role = user_role
        self.user_id = user_id

    def execute(
        self,
        db: Session,
        session_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        is_customer_mode = self.user_role in ("public", "buyer")
        restricted_agency_tools = {
            "get_sales_overview_analytics",
            "get_priority_leads_intelligence",
            "get_representative_performance_analytics",
            "get_property_demand_analytics",
            "get_sales_funnel_and_forecast",
            "create_followup_task",
            "get_due_followups",
        }
        if is_customer_mode and tool_name in restricted_agency_tools:
            return {
                "status": "forbidden",
                "message": "Internal agency analytics and CRM management tools are restricted to authorized agency administrators.",
            }

        # 1. Search Properties in Agency Catalog
        if tool_name == "search_properties":
            query = arguments.get("query")
            city = arguments.get("city")
            locality = arguments.get("locality")
            prop_type = arguments.get("property_type")
            bhk = arguments.get("bhk")
            min_price = arguments.get("min_price")
            max_price = arguments.get("max_price")
            possession_status = arguments.get("possession_status")

            from app.services import matching_service

            results = matching_service.search_properties_advanced(
                db=db,
                agency_id=self.agency_id,
                query_str=query,
                city=city,
                locality=locality,
                property_type=prop_type,
                bhk=bhk,
                min_price=float(min_price) if min_price is not None else None,
                max_price=float(max_price) if max_price is not None else None,
                possession_status=possession_status,
                only_public=is_customer_mode,
                page=1,
                page_size=6,
            )
            items = []
            for p in results.items:
                items.append(
                    {
                        "id": p.id,
                        "title": p.property_title,
                        "project_name": p.project_name,
                        "developer_name": p.developer_name,
                        "property_type": p.property_type,
                        "bhk": p.bhk,
                        "price": p.price,
                        "built_up_area": p.built_up_area,
                        "city": p.city,
                        "locality": p.locality,
                        "possession_status": p.possession_status,
                        "property_status": p.property_status,
                        "is_demo": p.is_demo,
                    }
                )
            return {
                "status": "ok",
                "total_found": results.total,
                "properties": items,
                "message": (
                    f"Found {results.total} matching properties in agency catalog."
                    if items
                    else "No properties found matching these exact criteria in agency inventory."
                ),
            }

        # 2. Get Property Details
        if tool_name == "get_property_details":
            prop_id = int(arguments.get("property_id") or 0)
            from app.models.property import Property

            prop_q = db.query(Property).filter(
                Property.id == prop_id,
                Property.agency_id == self.agency_id,
            )
            if is_customer_mode:
                prop_q = prop_q.filter(
                    Property.approval_status == "approved",
                    Property.is_published == True,
                )
            prop = prop_q.first()
            if not prop:
                return {
                    "status": "not_found",
                    "message": f"Property #{prop_id} was not found in your agency's inventory.",
                }
            return {
                "status": "ok",
                "property": {
                    "id": prop.id,
                    "title": prop.property_title,
                    "project": prop.project_name,
                    "developer": prop.developer_name,
                    "type": prop.property_type,
                    "bhk": prop.bhk,
                    "price": prop.price,
                    "price_per_sqft": prop.price_per_sqft,
                    "built_up_area": prop.built_up_area,
                    "carpet_area": prop.carpet_area,
                    "city": prop.city,
                    "locality": prop.locality,
                    "address": prop.full_address,
                    "possession_status": prop.possession_status,
                    "possession_date": prop.possession_date,
                    "furnishing": prop.furnishing_status,
                    "rera_number": prop.rera_number,
                    "amenities": _safe_amenities(prop.amenities),
                    "description": prop.description,
                    "status": prop.property_status,
                    "is_demo": prop.is_demo,
                },
            }

        # 3. Find Similar Properties
        if tool_name == "find_similar_properties":
            prop_id = int(arguments.get("property_id") or 0)
            from app.services import matching_service

            sims = matching_service.find_similar_properties(
                db,
                agency_id=self.agency_id,
                property_id=prop_id,
                limit=3,
                only_public=is_customer_mode,
            )
            return {
                "status": "ok",
                "property_id": prop_id,
                "similar_properties": [
                    {
                        "id": p.id,
                        "title": p.property_title,
                        "project": p.project_name,
                        "bhk": p.bhk,
                        "price": p.price,
                        "locality": p.locality,
                        "city": p.city,
                        "is_demo": p.is_demo,
                    }
                    for p in sims.similar_properties
                ],
            }

        # 4. Get Buyer Recommendations
        if tool_name == "get_buyer_recommendations":
            lead_id = arguments.get("lead_id")
            if not lead_id:
                lead = self.conversation_manager.get_lead_for_session(db, session_id)
                lead_id = lead.id if lead else None
            if not lead_id:
                return {
                    "status": "error",
                    "message": "No active lead found for this conversation session. Please collect buyer requirements first.",
                }
            from app.services import matching_service

            recs = matching_service.find_property_matches_for_lead(
                db, agency_id=self.agency_id, lead_id=int(lead_id), min_score=30, limit=4
            )
            return {
                "status": "ok",
                "lead_id": lead_id,
                "recommendations": [
                    {
                        "property_id": r.property.id,
                        "property_title": r.property.property_title,
                        "price": r.property.price,
                        "bhk": r.property.bhk,
                        "locality": r.property.locality,
                        "city": r.property.city,
                        "match_score": r.match_score,
                        "compatibility_tier": r.compatibility_tier,
                        "matching_criteria": r.matching_criteria,
                        "unmatched_criteria": r.unmatched_criteria,
                        "explanation": r.explanation,
                        "is_demo": r.property.is_demo,
                    }
                    for r in recs
                ],
            }

        # 5. Compare Properties Side-by-Side
        if tool_name == "compare_properties":
            raw_ids = arguments.get("property_ids") or []
            if isinstance(raw_ids, str):
                prop_ids = [int(x.strip()) for x in raw_ids.split(",") if x.strip().isdigit()]
            else:
                prop_ids = [int(x) for x in raw_ids if str(x).isdigit()]

            from app.models.property import Property

            props_q = db.query(Property).filter(
                Property.id.in_(prop_ids),
                Property.agency_id == self.agency_id,
            )
            if is_customer_mode:
                props_q = props_q.filter(
                    Property.approval_status == "approved",
                    Property.is_published == True,
                )
            props = props_q.all()
            if not props:
                return {
                    "status": "error",
                    "message": "None of the requested properties were found in agency inventory.",
                }
            comparison = []
            for p in props:
                comparison.append(
                    {
                        "id": p.id,
                        "title": p.property_title,
                        "project": p.project_name,
                        "developer": p.developer_name,
                        "price": p.price,
                        "price_per_sqft": p.price_per_sqft,
                        "bhk": p.bhk,
                        "area": p.built_up_area,
                        "furnishing": p.furnishing_status,
                        "possession": p.possession_status,
                        "amenities": _safe_amenities(p.amenities),
                        "locality": p.locality,
                        "city": p.city,
                        "is_demo": p.is_demo,
                    }
                )
            return {
                "status": "ok",
                "count": len(comparison),
                "comparison_matrix": comparison,
            }

        # 6. Save or Update Buyer Lead (Conversational Qualification)
        if tool_name == "save_or_update_buyer_lead":
            session_obj = self.conversation_manager.get_session(db, session_id)
            lead = session_obj.lead if session_obj and session_obj.lead else None

            phone = arguments.get("phone")
            email = arguments.get("email")
            from app.models.lead import Lead, LeadActivity

            if not lead and (phone or email):
                query_filt = [Lead.agency_id == self.agency_id]
                clauses = []
                if phone:
                    clauses.append(Lead.phone_number == str(phone).strip())
                if email:
                    clauses.append(Lead.email == str(email).strip().lower())
                lead = db.query(Lead).filter(*query_filt, or_(*clauses)).first()

            now = datetime.now(timezone.utc)
            is_new = False
            if not lead:
                is_new = True
                lead = Lead(
                    agency_id=self.agency_id,
                    buyer_user_id=self.user_id if self.user_role == "buyer" else None,
                    full_name=arguments.get("full_name") or "New Prospect",
                    lead_source="ai_assistant",
                    lead_status="new",
                    lead_temperature="warm",
                    created_at=now,
                    updated_at=now,
                )
                db.add(lead)
                db.flush()
                if session_obj:
                    session_obj.lead_id = lead.id

            if arguments.get("full_name"):
                lead.full_name = str(arguments["full_name"]).strip()
                lead.name = lead.full_name
            if arguments.get("phone"):
                lead.phone_number = str(arguments["phone"]).strip()
                lead.phone = lead.phone_number
            if arguments.get("email"):
                lead.email = str(arguments["email"]).strip().lower()
            if arguments.get("budget_min") is not None:
                lead.budget_min = float(arguments["budget_min"])
            if arguments.get("budget_max") is not None:
                lead.budget_max = float(arguments["budget_max"])
            if arguments.get("preferred_city"):
                lead.preferred_city = str(arguments["preferred_city"]).strip()
            if arguments.get("preferred_locality"):
                lead.preferred_locality = str(arguments["preferred_locality"]).strip()
            if arguments.get("preferred_property_type"):
                lead.preferred_property_type = str(arguments["preferred_property_type"]).strip()
            if arguments.get("preferred_bhk"):
                lead.preferred_bhk = str(arguments["preferred_bhk"]).strip()
            if arguments.get("preferred_area_min") is not None:
                lead.preferred_area_min = float(arguments["preferred_area_min"])
            if arguments.get("preferred_area_max") is not None:
                lead.preferred_area_max = float(arguments["preferred_area_max"])
            if arguments.get("purpose"):
                lead.purpose = str(arguments["purpose"]).strip().lower()
            if arguments.get("notes"):
                note_str = str(arguments["notes"]).strip()
                lead.notes = f"{lead.notes}\n{note_str}".strip() if lead.notes else note_str

            lead.updated_at = now

            # Deterministic qualification scoring
            req_text = f"{lead.preferred_bhk or ''} in {lead.preferred_locality or lead.preferred_city or 'Preferred City'}".strip()
            if len(req_text) < 12:
                req_text = f"{req_text} property purchase inquiry"
            profile_dict = {
                "name": lead.full_name,
                "phone": lead.phone_number,
                "email": lead.email,
                "company": lead.preferred_city or "Individual Buyer",
                "product_interest": lead.preferred_property_type or lead.preferred_bhk or "Residential Real Estate",
                "requirements": req_text,
                "budget": f"{lead.budget_min or 0} - {lead.budget_max or 0} INR",
                "timeline": "immediate" if lead.purpose == "buy" else "3 months",
            }
            qual = score_lead_profile(profile_dict)
            lead.lead_score = qual.lead_score
            lead.lead_category = qual.lead_category
            if qual.lead_category == "HOT":
                lead.lead_temperature = "hot"
            elif qual.lead_category == "WARM":
                lead.lead_temperature = "warm"
            else:
                lead.lead_temperature = "cold"

            # Log audit activity in timeline
            act = LeadActivity(
                agency_id=self.agency_id,
                lead_id=lead.id,
                activity_type="conversational_requirement_saved" if not is_new else "lead_created",
                title="Conversation Requirement Captured" if not is_new else "Lead Created via AI Assistant",
                description=(
                    f"AI Assistant captured buyer requirements: {lead.preferred_bhk or ''} in "
                    f"{lead.preferred_locality or lead.preferred_city or 'Preferred City'} "
                    f"(Budget: ₹{lead.budget_min or 0} - ₹{lead.budget_max or 0})."
                ),
                created_at=now,
            )
            db.add(act)
            db.commit()
            db.refresh(lead)

            # Update session memory
            self.conversation_manager.update_session_memory(
                db,
                session_id,
                {
                    "lead_id": lead.id,
                    "name": lead.full_name,
                    "phone": lead.phone_number,
                    "email": lead.email,
                    "city": lead.preferred_city,
                    "locality": lead.preferred_locality,
                    "bhk": lead.preferred_bhk,
                    "property_type": lead.preferred_property_type,
                    "budget_min": lead.budget_min,
                    "budget_max": lead.budget_max,
                },
            )

            return {
                "status": "ok",
                "lead_id": lead.id,
                "full_name": lead.full_name,
                "lead_score": lead.lead_score,
                "lead_temperature": lead.lead_temperature,
                "lead_category": lead.lead_category,
                "saved_fields": [k for k in arguments.keys() if arguments[k] is not None],
            }

        # 7. Search Knowledge Base (Agency Isolated)
        if tool_name == "search_knowledge_base":
            query = str(arguments.get("query") or "").strip()
            from app.models.knowledge import KnowledgeDocument
            from app.services import knowledge_service

            search_result = knowledge_service.search_agency_knowledge(
                agency_id=self.agency_id, query=query, top_k=self.rag_top_k
            )
            if not search_result["available"]:
                # Legacy vector store fallback ONLY when multi-tenant KnowledgeDocument table is unused
                if (
                    db.query(KnowledgeDocument).count() == 0
                    and self.vector_store is not None
                    and self.vector_store.is_persisted()
                ):
                    vs_res = self.vector_store.search(query, top_k=self.rag_top_k)
                    if vs_res.get("available"):
                        return {
                            "status": "ok",
                            "sources": vs_res["sources"],
                        }
                return {
                    "status": "no_match",
                    "sources": [],
                    "message": "No relevant information was found in your agency's verified knowledge base documents.",
                }
            return {
                "status": "ok",
                "sources": search_result["sources"],
            }

        # 8. Customer Context
        if tool_name == "get_customer_context":
            memory = self.conversation_manager.get_session_memory(db, session_id)
            lead = self.conversation_manager.get_lead_for_session(db, session_id)
            return {
                "status": "ok",
                "session_memory": memory,
                "lead_id": lead.id if lead else None,
                "lead_details": (
                    {
                        "id": lead.id,
                        "name": lead.full_name or lead.name,
                        "budget": f"{lead.budget_min} - {lead.budget_max}" if lead.budget_min or lead.budget_max else None,
                        "city": lead.preferred_city,
                        "locality": lead.preferred_locality,
                        "bhk": lead.preferred_bhk,
                        "temperature": lead.lead_temperature,
                    }
                    if lead
                    else None
                ),
            }

        # 9. Legacy Save Lead to CRM
        if tool_name == "save_lead_to_crm":
            cleaned = {k: v for k, v in arguments.items() if v is not None and v != ""}
            self.conversation_manager.update_session_memory(db, session_id, cleaned)
            lead = crm_service.upsert_lead_from_memory(db, session_id, cleaned)
            return {
                "status": "ok",
                "lead_id": lead.id,
                "lead_score": lead.lead_score,
                "lead_category": lead.lead_category,
                "saved_fields": list(cleaned.keys()),
            }

        # 10. Qualify Lead
        if tool_name == "qualify_lead":
            memory = self.conversation_manager.get_session_memory(db, session_id)
            lead = self.conversation_manager.get_lead_for_session(db, session_id)
            profile = dict(memory)
            if lead:
                for key in (
                    "name",
                    "email",
                    "company",
                    "company_size",
                    "product_interest",
                    "budget",
                    "requirements",
                    "timeline",
                ):
                    val = getattr(lead, key, None)
                    if val:
                        profile[key] = val
            qual = score_lead_profile(profile)
            if lead:
                lead.lead_score = qual.lead_score
                lead.lead_category = qual.lead_category
                lead.urgency = qual.urgency
                db.commit()
            return {
                "status": "ok",
                "lead_score": qual.lead_score,
                "lead_category": qual.lead_category,
                "urgency": qual.urgency,
                "breakdown": qual.breakdown,
                "note": qual.model_disclaimer,
            }

        # 11. Analyze Sentiment
        if tool_name == "analyze_sentiment":
            utterance = str(arguments.get("utterance") or "")
            res = analyze_customer_text(utterance)
            crm_service.apply_sentiment_to_session_and_lead(
                db=db,
                session_id=session_id,
                sentiment=res.sentiment,
                urgency=res.urgency,
                new_objections=res.objections,
            )
            return {
                "status": "ok",
                "sentiment": res.sentiment,
                "purchase_interest": res.purchase_interest,
                "urgency": res.urgency,
                "objections": res.objections,
                "analysis_method": res.analysis_method,
            }

        # 12. Check Available Slots
        if tool_name == "check_available_slots":
            try:
                date_str = resolve_scheduling_date(
                    str(arguments.get("date") or ""), self.timezone_name
                )
            except SchedulingDateError as exc:
                return {"status": "error", "message": str(exc)}
            try:
                slots = appointment_service.get_available_slots(db, date_str)
                return {
                    "status": "ok",
                    "date": date_str,
                    "available_slots": slots,
                }
            except AppointmentValidationError as exc:
                return {"status": "error", "message": str(exc)}

        # 13. Book Appointment / Site Visit
        if tool_name == "book_appointment":
            try:
                date_str = resolve_scheduling_date(
                    str(arguments.get("date") or ""), self.timezone_name
                )
            except SchedulingDateError as exc:
                return {"status": "error", "message": str(exc)}
            time_str = str(arguments.get("time") or "").strip()
            topic = arguments.get("topic")
            lead = self.conversation_manager.get_lead_for_session(db, session_id)
            if not lead:
                memory = self.conversation_manager.get_session_memory(db, session_id)
                saved = crm_service.upsert_lead_from_memory(db, session_id, memory)
                lead_id = saved.id
            else:
                lead_id = lead.id
            try:
                appt = appointment_service.book_appointment(
                    db=db,
                    lead_id=lead_id,
                    scheduled_date=date_str,
                    scheduled_time=time_str,
                    topic=str(topic) if topic else "Property Walkthrough",
                )
                return {
                    "status": "confirmed",
                    "appointment_id": appt.id,
                    "lead_id": appt.lead_id,
                    "scheduled_date": appt.scheduled_date,
                    "scheduled_time": appt.scheduled_time,
                }
            except AppointmentConflictError as exc:
                return {"status": "conflict", "message": str(exc)}
            except AppointmentValidationError as exc:
                return {"status": "error", "message": str(exc)}

        # 14. Generate Call Summary
        if tool_name == "generate_call_summary":
            next_action = arguments.get("next_action")
            try:
                summary = summary_service.generate_and_save_summary(
                    db=db,
                    session_id=session_id,
                    next_action=str(next_action) if next_action else None,
                )
                return {
                    "status": "ok",
                    "summary_id": summary.id,
                    "lead_category": summary.lead_category,
                    "appointment_status": summary.appointment_status,
                }
            except ValueError as exc:
                return {"status": "error", "message": str(exc)}

        # 15. Create Follow-up
        if tool_name == "create_followup":
            title = str(arguments.get("title") or "Follow-up Task").strip()
            raw_date = str(arguments.get("date") or "").strip()
            try:
                date_str = resolve_scheduling_date(raw_date, self.timezone_name)
            except SchedulingDateError as exc:
                return {"status": "error", "message": str(exc)}
            time_str = str(arguments.get("time") or "10:00").strip()
            fu_type = str(arguments.get("followup_type") or "call").strip().lower()
            if fu_type not in ("call", "whatsapp", "email", "meeting", "site_visit", "general"):
                fu_type = "call"
            priority = str(arguments.get("priority") or "medium").strip().lower()
            if priority not in ("low", "medium", "high", "urgent"):
                priority = "medium"
            description = arguments.get("description")

            lead_id = arguments.get("lead_id")
            if not lead_id:
                lead = self.conversation_manager.get_lead_for_session(db, session_id)
                if not lead:
                    memory = self.conversation_manager.get_session_memory(db, session_id)
                    lead = crm_service.upsert_lead_from_memory(db, session_id, memory)
                lead_id = lead.id

            try:
                fu_resp = followup_service.create_followup(
                    db=db,
                    agency_id=self.agency_id,
                    payload=FollowUpCreate(
                        lead_id=lead_id,
                        title=title,
                        description=str(description) if description else None,
                        followup_type=fu_type,
                        scheduled_date=date_str,
                        scheduled_time=time_str,
                        priority=priority,
                    ),
                )
                return {
                    "status": "ok",
                    "followup_id": fu_resp.id,
                    "lead_id": fu_resp.lead_id,
                    "title": fu_resp.title,
                    "scheduled_date": fu_resp.scheduled_date,
                    "scheduled_time": fu_resp.scheduled_time,
                    "priority": fu_resp.priority,
                }
            except Exception as exc:
                return {"status": "error", "message": str(exc)}

        # 16. List Pending Follow-ups
        if tool_name == "list_pending_followups":
            lead_id = arguments.get("lead_id")
            date_filter = arguments.get("date")
            res = followup_service.list_followups(
                db=db,
                agency_id=self.agency_id,
                lead_id=int(lead_id) if lead_id else None,
                status_filter="pending",
                date_filter=str(date_filter) if date_filter else None,
            )
            return {
                "status": "ok",
                "total": res.total,
                "followups": [
                    {
                        "id": f.id,
                        "title": f.title,
                        "lead_id": f.lead_id,
                        "lead_name": f.lead_name,
                        "scheduled_date": f.scheduled_date,
                        "scheduled_time": f.scheduled_time,
                        "priority": f.priority,
                        "type": f.followup_type,
                    }
                    for f in res.items
                ],
            }

        # 17. Check Representative Availability
        if tool_name == "check_representative_availability":
            rep_id = int(arguments.get("rep_id") or 0)
            raw_date = str(arguments.get("date") or "").strip()
            try:
                date_str = resolve_scheduling_date(raw_date, self.timezone_name)
            except SchedulingDateError as exc:
                return {"status": "error", "message": str(exc)}
            try:
                avail = appointment_service.check_representative_availability(
                    db=db, rep_id=rep_id, target_date=date_str, agency_id=self.agency_id
                )
                return {
                    "status": "ok",
                    "rep_id": avail.rep_id,
                    "rep_name": avail.rep_name,
                    "date": avail.date,
                    "available": avail.available,
                    "available_slots": avail.available_slots,
                    "booked_slots": avail.booked_slots,
                }
            except Exception as exc:
                return {"status": "error", "message": str(exc)}

        # 18. Schedule Site Visit
        if tool_name == "schedule_site_visit":
            raw_date = str(arguments.get("date") or "").strip()
            try:
                date_str = resolve_scheduling_date(raw_date, self.timezone_name)
            except SchedulingDateError as exc:
                return {"status": "error", "message": str(exc)}
            time_str = str(arguments.get("time") or "").strip()
            prop_id = arguments.get("property_id")
            location = arguments.get("location")
            notes = arguments.get("notes")

            lead_id = arguments.get("lead_id")
            if not lead_id:
                lead = self.conversation_manager.get_lead_for_session(db, session_id)
                if not lead:
                    memory = self.conversation_manager.get_session_memory(db, session_id)
                    lead = crm_service.upsert_lead_from_memory(db, session_id, memory)
                lead_id = lead.id

            try:
                appt = appointment_service.book_appointment(
                    db=db,
                    lead_id=lead_id,
                    scheduled_date=date_str,
                    scheduled_time=time_str,
                    topic="Site Visit & Walkthrough",
                    agency_id=self.agency_id,
                    property_id=int(prop_id) if prop_id else None,
                    appointment_type="site_visit",
                    location=str(location) if location else None,
                    notes=str(notes) if notes else None,
                )
                return {
                    "status": "confirmed",
                    "appointment_id": appt.id,
                    "lead_id": appt.lead_id,
                    "property_id": appt.property_id,
                    "property_title": appt.property_title,
                    "scheduled_date": appt.scheduled_date,
                    "scheduled_time": appt.scheduled_time,
                    "location": appt.location,
                }
            except AppointmentConflictError as exc:
                return {"status": "conflict", "message": str(exc)}
            except AppointmentValidationError as exc:
                return {"status": "error", "message": str(exc)}

        # 19. Reschedule Appointment
        if tool_name == "reschedule_appointment":
            appt_id = int(arguments.get("appointment_id") or 0)
            raw_date = str(arguments.get("new_date") or "").strip()
            try:
                date_str = resolve_scheduling_date(raw_date, self.timezone_name)
            except SchedulingDateError as exc:
                return {"status": "error", "message": str(exc)}
            new_time = str(arguments.get("new_time") or "").strip()
            reason = arguments.get("reason")
            try:
                res = appointment_service.reschedule_appointment(
                    db=db,
                    agency_id=self.agency_id,
                    appointment_id=appt_id,
                    new_date=date_str,
                    new_time=new_time,
                    reason=str(reason) if reason else None,
                )
                return {
                    "status": "rescheduled",
                    "appointment_id": res.id,
                    "scheduled_date": res.scheduled_date,
                    "scheduled_time": res.scheduled_time,
                }
            except AppointmentConflictError as exc:
                return {"status": "conflict", "message": str(exc)}
            except Exception as exc:
                return {"status": "error", "message": str(exc)}

        # 20. Get Upcoming Appointments
        if tool_name == "get_upcoming_appointments":
            lead_id = arguments.get("lead_id")
            date_filter = arguments.get("date") or "upcoming"
            appts = appointment_service.list_appointments(
                db=db,
                agency_id=self.agency_id,
                lead_id=int(lead_id) if lead_id else None,
                date_filter=str(date_filter),
            )
            return {
                "status": "ok",
                "total": len(appts),
                "appointments": [
                    {
                        "id": a.id,
                        "lead_id": a.lead_id,
                        "lead_name": a.lead_name,
                        "property_title": a.property_title,
                        "appointment_type": a.appointment_type,
                        "scheduled_date": a.scheduled_date,
                        "scheduled_time": a.scheduled_time,
                        "status": a.status,
                        "location": a.location,
                    }
                    for a in appts
                ],
            }

        # 21. Phase 8 BI: Sales Overview Analytics
        if tool_name == "get_sales_overview_analytics":
            from app.services import analytics_service

            overview = analytics_service.get_advanced_overview(
                db=db,
                agency_id=self.agency_id,
                start_date=arguments.get("start_date"),
                end_date=arguments.get("end_date"),
                city=arguments.get("city"),
                user_role=self.user_role,
                user_id=self.user_id,
            )
            return {
                "status": "ok",
                "total_leads": overview.total_leads,
                "hot_leads": overview.hot_leads,
                "qualified_leads": overview.qualified_leads,
                "converted_leads": overview.converted_leads,
                "lead_conversion_rate_pct": overview.lead_conversion_rate,
                "overdue_followups": overview.overdue_followups,
                "site_visits_scheduled": overview.site_visits_scheduled,
                "active_pipeline_value_inr_estimate": overview.active_pipeline_value,
                "weighted_pipeline_value_inr_estimate": overview.weighted_pipeline_value,
                "insights": [i.model_dump() for i in overview.insights],
            }

        # 22. Phase 8 BI: Priority Leads Intelligence
        if tool_name == "get_priority_leads_intelligence":
            from app.services import intelligence_service

            seg = str(arguments.get("segment") or "all").lower()
            if seg not in ("all", "high_priority", "declining_engagement", "needs_followup", "upcoming_visits", "inactive"):
                seg = "all"
            limit = int(arguments.get("limit") or 8)
            rep_filter = self.user_id if self.user_role == "sales_rep" else None
            res = intelligence_service.list_leads_intelligence(
                db=db,
                agency_id=self.agency_id,
                segment=seg,
                assigned_rep_id=rep_filter,
                page=1,
                page_size=min(20, max(1, limit)),
            )
            return {
                "status": "ok",
                "segment_counts": res.segment_counts,
                "leads": [
                    {
                        "lead_id": item.lead_id,
                        "name": item.lead_name,
                        "status": item.lead_status,
                        "score": item.score,
                        "category": item.category,
                        "conversion_probability_pct": item.conversion_prediction.percentage,
                        "is_estimate": item.conversion_prediction.is_estimate,
                        "prediction_label": item.conversion_prediction.prediction_label,
                        "overdue_followups": item.engagement_indicators.overdue_followups,
                        "recommended_next_action": item.recommended_next_action,
                    }
                    for item in res.items
                ],
            }

        # 23. Phase 8 BI: Representative Performance Analytics
        if tool_name == "get_representative_performance_analytics":
            from app.services import analytics_service

            rep_res = analytics_service.get_representative_performance(
                db=db,
                agency_id=self.agency_id,
                user_role=self.user_role,
                user_id=self.user_id or 0,
                start_date=arguments.get("start_date"),
                end_date=arguments.get("end_date"),
            )
            return {
                "status": "ok",
                "rbac_scope": rep_res.rbac_scope,
                "team_summary": rep_res.team_summary.model_dump(),
                "representatives": [r.model_dump() for r in rep_res.representatives],
                "limitation_note": rep_res.limitation_note,
            }

        # 24. Phase 8 BI: Property Demand Intelligence
        if tool_name == "get_property_demand_analytics":
            from app.services import analytics_service

            demand = analytics_service.get_property_demand(
                db=db,
                agency_id=self.agency_id,
                city=arguments.get("city"),
                property_type=arguments.get("property_type"),
            )
            return {
                "status": "ok",
                "top_cities": [c.model_dump() for c in demand.top_cities[:5]],
                "top_localities": [l.model_dump() for l in demand.top_localities[:5]],
                "bhk_demand": [b.model_dump() for b in demand.bhk_demand],
                "high_demand_properties": [p.model_dump() for p in demand.high_demand_properties[:5]],
                "inventory_breakdown": demand.inventory_breakdown,
                "methodology_note": demand.methodology_note,
            }

        # 25. Phase 8 BI: Sales Funnel & Revenue Forecast
        if tool_name == "get_sales_funnel_and_forecast":
            from app.services import analytics_service

            funnel = analytics_service.get_sales_funnel(
                db=db,
                agency_id=self.agency_id,
                start_date=arguments.get("start_date"),
                end_date=arguments.get("end_date"),
            )
            forecast = analytics_service.get_revenue_forecast(
                db=db,
                agency_id=self.agency_id,
                start_date=arguments.get("start_date"),
                end_date=arguments.get("end_date"),
            )
            return {
                "status": "ok",
                "funnel_total_leads": funnel.total_leads,
                "overall_conversion_rate_pct": funnel.overall_conversion_rate,
                "biggest_drop_off_stage": funnel.biggest_drop_off_stage,
                "stages": [s.model_dump() for s in funnel.stages],
                "forecast": {
                    "confirmed_deal_value_inr": forecast.converted_deal_value,
                    "potential_pipeline_value_inr_estimate": forecast.potential_pipeline_value,
                    "weighted_pipeline_value_inr_estimate": forecast.weighted_pipeline_value,
                    "forecasted_conversions_estimate": forecast.forecasted_conversions,
                    "assumptions": forecast.assumptions,
                },
            }

        return {"status": "error", "message": f"Unknown tool: {tool_name}"}
