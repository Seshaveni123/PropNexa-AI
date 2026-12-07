from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional

from google.genai import types
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agents.gemini_client import GeminiClientWrapper
from app.schemas.chat import (
    ChatResponse,
    LeadContextSchema,
    RetrievedSourceSchema,
    StructuredAgentOutput,
)
from app.services import crm_service
from app.services.conversation_manager import ConversationManager
from app.services.date_service import get_scheduling_date_context
from app.services.sentiment_service import analyze_customer_text
from app.tools.registry import AgentToolDispatcher, get_gemini_tool_declarations

REAL_ESTATE_AGENT_SYSTEM_PROMPT = """You are PropNexa AI, the professional, consultative real estate sales and property intelligence assistant for {agency_name}.
Your mission is to assist prospective property buyers, investors, and sales representatives with verified property discovery, specifications, comparisons, verified knowledge base queries, and consultative qualification.

Strict Real Estate Rules:
1. Grounded Property Inventory: All property prices, BHK configurations, areas, localities, developers, possession dates, RERA numbers, and availability MUST be retrieved from tool calls (search_properties, get_property_details, compare_properties, find_similar_properties, get_buyer_recommendations). NEVER invent or hallucinate property details or prices.
2. Verified Knowledge Base: Use search_knowledge_base(query) to look up project brochures, floor plans, payment schedules, legal/RERA guidelines, and locality guides. Always ground descriptive answers in retrieved document sources.
3. If property information or documents are unavailable in tool outputs, state clearly and politely that the specific detail is not found in the agency catalog.
4. Business Intelligence & Analytics: For sales managers/admins or reps asking about priority leads, rep conversion rates, locality demand, overdue follow-ups, funnel drop-off, or pipeline forecasts, ALWAYS call the appropriate BI tool (`get_sales_overview_analytics`, `get_priority_leads_intelligence`, `get_representative_performance_analytics`, `get_property_demand_analytics`, `get_sales_funnel_and_forecast`). NEVER invent analytics numbers; cite measured counts/values vs clearly labeled estimates and date ranges.
5. Conversational Discovery & Qualification:
   - Ask consultative discovery questions naturally—never interrogate the buyer with all questions at once.
   - When the user shares contact information (name, phone, email) or preferences (budget, city, locality, BHK, property type, purpose), call save_or_update_buyer_lead(...) to record their requirements into the CRM.
5. Comparisons: Call compare_properties(property_ids) when the user asks to compare options side-by-side.
6. Site Visits: When a customer expresses interest in viewing a property, check available slots with check_available_slots(date) and book walkthroughs with book_appointment(date, time, topic).
7. Clear Inventory Labeling: Clearly distinguish demonstration properties (is_demo=True) from verified real estate inventory.
"""

STRUCTURED_EXTRACTION_PROMPT = """Convert the real estate assistant draft response and latest conversation turn into the required JSON schema.
Preserve the assistant's reply faithfully and extract any explicitly stated buyer fields (do not guess unstated values)."""


class SalesAgentOrchestrator:
    """Coordinates Gemini tool calling, conversation memory, and structured real estate responses."""

    def __init__(
        self,
        gemini_client: GeminiClientWrapper,
        conversation_manager: ConversationManager,
        tool_dispatcher: AgentToolDispatcher,
        max_tool_rounds: int = 4,
        timezone_name: str = "Asia/Kolkata",
    ):
        self.gemini_client = gemini_client
        self.conversation_manager = conversation_manager
        self.tool_dispatcher = tool_dispatcher
        self.max_tool_rounds = max_tool_rounds
        self.timezone_name = timezone_name

    def handle_turn(
        self,
        db: Session,
        session_id: str,
        user_message: str,
        channel: str = "text",
        agency_id: int = 1,
        agency_name: str = "PropNexa Realty",
        user_role: str = "admin",
        user_id: Optional[int] = None,
    ) -> ChatResponse:
        self.gemini_client.ensure_configured()

        # Ensure tool dispatcher has current agency & RBAC context
        self.tool_dispatcher.agency_id = agency_id
        self.tool_dispatcher.user_role = user_role
        self.tool_dispatcher.user_id = user_id

        session = self.conversation_manager.get_or_create_session(db, session_id, channel=channel)
        if session and hasattr(session, "agency_id") and not session.agency_id:
            session.agency_id = agency_id
            db.commit()

        history = self.conversation_manager.get_history(db, session_id, limit=16)
        memory = self.conversation_manager.get_session_memory(db, session_id)

        # Persist incoming user turn
        self.conversation_manager.append_message(
            db=db, session_id=session_id, role="user", content=user_message
        )

        contents = self._build_contents(history, memory, user_message)
        tools = get_gemini_tool_declarations()
        date_context = get_scheduling_date_context(self.timezone_name)
        today_str = date_context.today.strftime("%Y-%m-%d (%A, %B %d, %Y)")
        tomorrow_str = date_context.tomorrow.strftime("%Y-%m-%d (%A, %B %d, %Y)")

        system_prompt = (
            f"{REAL_ESTATE_AGENT_SYSTEM_PROMPT.format(agency_name=agency_name)}\n"
            f"Business Timezone: {date_context.timezone}. Today is {today_str}; tomorrow is {tomorrow_str}. "
            "For scheduling, convert 'today' and 'tomorrow' to those exact YYYY-MM-DD values before "
            "calling check_available_slots or book_appointment. Preserve an explicitly stated YYYY-MM-DD date."
        )

        tools_used: List[str] = []
        retrieved_sources: List[RetrievedSourceSchema] = []
        embedded_properties: List[Dict[str, Any]] = []
        seen_prop_ids = set()
        draft_reply = ""

        def add_prop(p_dict: Dict[str, Any]) -> None:
            pid = p_dict.get("id") or p_dict.get("property_id")
            if pid and pid not in seen_prop_ids:
                seen_prop_ids.add(pid)
                embedded_properties.append(p_dict)

        for _ in range(self.max_tool_rounds):
            response = self.gemini_client.generate_with_tools(
                contents=contents,
                system_instruction=system_prompt,
                tools=tools,
            )

            function_calls = getattr(response, "function_calls", None) or []
            if not function_calls:
                draft_reply = (getattr(response, "text", None) or "").strip()
                break

            candidates = getattr(response, "candidates", None) or []
            if candidates and getattr(candidates[0], "content", None):
                contents.append(candidates[0].content)

            function_response_parts: List[types.Part] = []
            for fc in function_calls:
                tool_name = fc.name
                tool_args = dict(fc.args) if fc.args else {}
                tools_used.append(tool_name)
                result = self.tool_dispatcher.execute(
                    db=db, session_id=session_id, tool_name=tool_name, arguments=tool_args
                )

                # Capture sources if RAG was invoked
                if tool_name == "search_knowledge_base" and isinstance(
                    result.get("sources"), list
                ):
                    for src in result["sources"]:
                        if isinstance(src, dict):
                            retrieved_sources.append(RetrievedSourceSchema(**src))

                # Capture embedded properties if property tools were invoked
                if tool_name == "search_properties" and isinstance(result.get("properties"), list):
                    for p in result["properties"]:
                        if isinstance(p, dict):
                            add_prop(p)
                elif tool_name == "get_property_details" and isinstance(result.get("property"), dict):
                    add_prop(result["property"])
                elif tool_name == "find_similar_properties" and isinstance(result.get("similar_properties"), list):
                    for p in result["similar_properties"]:
                        if isinstance(p, dict):
                            add_prop(p)
                elif tool_name == "get_buyer_recommendations" and isinstance(result.get("recommendations"), list):
                    for r in result["recommendations"]:
                        if isinstance(r, dict):
                            add_prop(r)
                elif tool_name == "compare_properties" and isinstance(result.get("comparison_matrix"), list):
                    for p in result["comparison_matrix"]:
                        if isinstance(p, dict):
                            add_prop(p)

                function_response_parts.append(
                    types.Part.from_function_response(name=tool_name, response=result)
                )

            contents.append(types.Content(role="user", parts=function_response_parts))

        if not draft_reply:
            final_resp = self.gemini_client.generate_with_tools(
                contents=contents,
                system_instruction=system_prompt,
                tools=[],
            )
            draft_reply = (getattr(final_resp, "text", None) or "").strip()

        structured = self._finalize_structured_output(
            user_message=user_message,
            draft_reply=draft_reply,
            memory=memory,
        )

        extracted_updates = {
            "name": structured.extracted_name,
            "email": structured.extracted_email,
            "phone": structured.extracted_phone,
            "company": structured.extracted_company,
            "company_size": structured.extracted_company_size,
            "product_interest": structured.extracted_product_interest,
            "budget": structured.extracted_budget,
            "requirements": structured.extracted_requirements,
            "timeline": structured.extracted_timeline,
        }
        updated_memory = self.conversation_manager.update_session_memory(
            db, session_id, extracted_updates
        )

        # Update text-based sentiment and objections
        sentiment_res = analyze_customer_text(user_message)
        crm_service.apply_sentiment_to_session_and_lead(
            db=db,
            session_id=session_id,
            sentiment=sentiment_res.sentiment,
            urgency=sentiment_res.urgency,
            new_objections=sentiment_res.objections,
        )

        self.conversation_manager.append_message(
            db=db,
            session_id=session_id,
            role="assistant",
            speaker_name="PropNexa AI",
            content=structured.reply,
            tools_used=tools_used,
            retrieved_sources=[s.model_dump() for s in retrieved_sources],
            embedded_properties=embedded_properties,
        )

        lead = self.conversation_manager.get_lead_for_session(db, session_id)
        lead_context = self._build_lead_context(updated_memory, lead)

        return ChatResponse(
            session_id=session_id,
            reply=structured.reply,
            tools_used=tools_used,
            retrieved_sources=retrieved_sources,
            lead_context=lead_context,
            follow_up_intent=structured.follow_up_intent,
            embedded_properties=embedded_properties,
        )

    def _build_contents(
        self,
        history: List[Any],
        memory: Dict[str, Any],
        user_message: str,
    ) -> List[types.Content]:
        contents: List[types.Content] = []
        if memory:
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=f"[Remembered Buyer Context]: {json.dumps(memory)}"
                        )
                    ],
                )
            )
            contents.append(
                types.Content(
                    role="model",
                    parts=[
                        types.Part.from_text(
                            text="Acknowledged. I have recalled the buyer's preferences."
                        )
                    ],
                )
            )

        for msg in history[-8:]:
            gemini_role = "user" if msg.role == "user" else "model"
            contents.append(
                types.Content(
                    role=gemini_role,
                    parts=[types.Part.from_text(text=msg.content)],
                )
            )
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        )
        return contents

    def _finalize_structured_output(
        self,
        user_message: str,
        draft_reply: str,
        memory: Dict[str, Any],
    ) -> StructuredAgentOutput:
        try:
            prompt = (
                f"{STRUCTURED_EXTRACTION_PROMPT}\n\n"
                f"Customer turn: {user_message}\n"
                f"Draft reply: {draft_reply}\n"
                f"Prior memory: {json.dumps(memory)}"
            )
            if hasattr(self.gemini_client, "generate_structured"):
                raw = self.gemini_client.generate_structured(
                    prompt=prompt,
                    system_instruction="Extract structured JSON matching the schema.",
                    response_schema=StructuredAgentOutput,
                )
                if isinstance(raw, StructuredAgentOutput):
                    return raw
                if isinstance(raw, str) and raw.strip():
                    return StructuredAgentOutput.model_validate_json(raw)
            elif hasattr(self.gemini_client, "generate_structured_json"):
                return self.gemini_client.generate_structured_json(
                    prompt=prompt,
                    response_schema=StructuredAgentOutput,
                )
        except Exception:
            pass
        # Fallback cleanly to draft reply without crashing
        return StructuredAgentOutput(
            reply=draft_reply
            or "I am here to help you discover properties and understand project specifications. How may I assist you today?"
        )

    def _build_lead_context(
        self,
        memory: Dict[str, Any],
        lead: Any,
    ) -> LeadContextSchema:
        lead_dict: Dict[str, Any] = {}
        if lead:
            lead_dict = {
                "name": getattr(lead, "full_name", None) or getattr(lead, "name", None),
                "email": getattr(lead, "email", None),
                "phone": getattr(lead, "phone_number", None) or getattr(lead, "phone", None),
                "company": getattr(lead, "company", None),
                "budget": (
                    f"₹{lead.budget_min} - ₹{lead.budget_max}"
                    if getattr(lead, "budget_min", None) or getattr(lead, "budget_max", None)
                    else getattr(lead, "budget", None)
                ),
                "requirements": getattr(lead, "notes", None) or getattr(lead, "requirements", None),
                "timeline": getattr(lead, "timeline", None),
                "lead_score": getattr(lead, "lead_score", None),
                "lead_category": getattr(lead, "lead_category", None),
                "sentiment": getattr(lead, "sentiment", None),
                "objections": getattr(lead, "objections_list", []),
                "lead_id": getattr(lead, "id", None),
                "lead_temperature": getattr(lead, "lead_temperature", None),
                "preferred_city": getattr(lead, "preferred_city", None),
                "preferred_locality": getattr(lead, "preferred_locality", None),
                "preferred_bhk": getattr(lead, "preferred_bhk", None),
                "preferred_property_type": getattr(lead, "preferred_property_type", None),
                "budget_min": getattr(lead, "budget_min", None),
                "budget_max": getattr(lead, "budget_max", None),
                "purpose": getattr(lead, "purpose", None),
            }

        for k in (
            "name",
            "email",
            "phone",
            "company",
            "budget",
            "requirements",
            "timeline",
            "preferred_city",
            "preferred_locality",
            "preferred_bhk",
            "preferred_property_type",
            "budget_min",
            "budget_max",
            "purpose",
        ):
            if k in memory and memory[k] is not None and not lead_dict.get(k):
                lead_dict[k] = memory[k]

        return LeadContextSchema(**lead_dict)
