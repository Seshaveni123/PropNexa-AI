from datetime import date, datetime, timedelta, timezone
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agents.gemini_client import GeminiClientWrapper
from app.models.entities import (
    Appointment,
    CallSummary,
    ConversationSession,
    FollowUp,
)
from app.models.lead import Lead, LeadActivity
from app.models.property import Property
from app.models.user import User
from app.schemas.analytics import (
    AIInsightsResponse,
    AdvancedAnalyticsOverviewResponse,
    BudgetBucketItem,
    CategoryCountItem,
    ConversionAnalyticsResponse,
    ConversionTrendPoint,
    DateRangeMeta,
    FunnelStageItem,
    FunnelTrendPoint,
    InsightHighlight,
    LeadSourceAnalyticsResponse,
    LeadSourcePerformanceItem,
    LocationDemandItem,
    MonthlyPipelineTrendPoint,
    PropertyDemandHighlight,
    PropertyDemandResponse,
    RepPerformanceItem,
    RepPerformanceResponse,
    RevenueForecastResponse,
    SalesFunnelResponse,
    TeamPerformanceSummary,
)
from app.schemas.crm import ActivityItem, SentimentDistribution
from app.services import intelligence_service
from app.services.matching_service import calculate_buyer_property_match

ACTIVE_APPT_STATUSES = {"scheduled", "confirmed", "Confirmed", "rescheduled"}
COMPLETED_APPT_STATUSES = {"completed", "Completed"}


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _parse_date_range(
    start_date: Optional[str], end_date: Optional[str]
) -> Tuple[Optional[datetime], Optional[datetime], DateRangeMeta]:
    start_dt: Optional[datetime] = None
    end_dt: Optional[datetime] = None

    if start_date:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", start_date):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start_date must be in YYYY-MM-DD format.",
            )
        start_dt = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)

    if end_date:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", end_date):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="end_date must be in YYYY-MM-DD format.",
            )
        end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc
        )

    if start_dt and end_dt and start_dt > end_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date.",
        )

    return start_dt, end_dt, DateRangeMeta(start_date=start_date, end_date=end_date)


def _filter_leads_query(
    db: Session,
    agency_id: Optional[int],
    start_dt: Optional[datetime] = None,
    end_dt: Optional[datetime] = None,
    city: Optional[str] = None,
    lead_source: Optional[str] = None,
    rep_id: Optional[int] = None,
):
    q = db.query(Lead)
    if agency_id is not None:
        q = q.filter(Lead.agency_id == agency_id)
    if start_dt:
        q = q.filter(Lead.created_at >= start_dt)
    if end_dt:
        q = q.filter(Lead.created_at <= end_dt)
    if city and city.lower() != "all":
        q = q.filter(Lead.preferred_city.ilike(city))
    if lead_source and lead_source.lower() != "all":
        q = q.filter(Lead.lead_source.ilike(lead_source))
    if rep_id is not None:
        q = q.filter(Lead.assigned_rep_id == rep_id)
    return q


def _estimate_lead_opportunity_value(
    lead: Lead, avg_city_price_map: Dict[str, float]
) -> float:
    """
    Determine eligible lead pipeline value without inventing confirmed revenue.
    Priority: explicit deal_value -> numeric budget midpoint -> None/0 (or city inventory median only if budget missing? Keep conservative!).
    """
    if lead.deal_value is not None and lead.deal_value > 0:
        return float(lead.deal_value)
    if lead.budget_min is not None and lead.budget_max is not None:
        return float((lead.budget_min + lead.budget_max) / 2.0)
    if lead.budget_max is not None and lead.budget_max > 0:
        return float(lead.budget_max)
    if lead.budget_min is not None and lead.budget_min > 0:
        return float(lead.budget_min)
    # Conservative fallback if buyer gave city preference with available inventory
    city_key = (lead.preferred_city or "").strip().lower()
    if city_key and city_key in avg_city_price_map:
        return float(avg_city_price_map[city_key])
    return 0.0


def _city_avg_price_map(db: Session, agency_id: Optional[int]) -> Dict[str, float]:
    q = db.query(func.lower(Property.city), func.avg(Property.price)).filter(
        Property.property_status == "Available"
    )
    if agency_id is not None:
        q = q.filter(Property.agency_id == agency_id)
    rows = q.group_by(func.lower(Property.city)).all()
    return {city_str: float(avg_p) for city_str, avg_p in rows if city_str and avg_p}


def get_advanced_overview(
    db: Session,
    agency_id: Optional[int],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    lead_source: Optional[str] = None,
    rep_id: Optional[int] = None,
    user_role: str = "admin",
    user_id: Optional[int] = None,
) -> AdvancedAnalyticsOverviewResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    effective_rep_id = user_id if (user_role == "sales_rep" and user_id) else rep_id
    date_meta.applied_filters = {
        "city": city,
        "lead_source": lead_source,
        "rep_id": effective_rep_id,
    }

    leads = _filter_leads_query(
        db,
        agency_id=agency_id,
        start_dt=start_dt,
        end_dt=end_dt,
        city=city,
        lead_source=lead_source,
        rep_id=effective_rep_id,
    ).all()
    lead_ids = [l.id for l in leads]

    if lead_ids:
        appointments = db.query(Appointment).filter(Appointment.lead_id.in_(lead_ids)).all()
        followups = db.query(FollowUp).filter(FollowUp.lead_id.in_(lead_ids)).all()
    else:
        appointments = []
        followups = []

    conv_q = db.query(func.count(ConversationSession.session_id))
    if agency_id is not None:
        conv_q = conv_q.filter(
            (ConversationSession.agency_id == agency_id) | (ConversationSession.agency_id.is_(None))
        )
    if start_dt:
        conv_q = conv_q.filter(ConversationSession.started_at >= start_dt)
    if end_dt:
        conv_q = conv_q.filter(ConversationSession.started_at <= end_dt)
    total_conversations = int(conv_q.scalar() or 0)

    total_leads = len(leads)
    hot_leads = sum(
        1 for l in leads if l.lead_category == "HOT" or (l.lead_temperature or "").lower() == "hot"
    )
    warm_leads = sum(
        1
        for l in leads
        if l.lead_category == "WARM"
        or ((l.lead_category not in ("HOT", "COLD")) and (l.lead_temperature or "").lower() == "warm")
    )
    cold_leads = sum(
        1
        for l in leads
        if l.lead_category == "COLD"
        or ((l.lead_category not in ("HOT", "WARM")) and (l.lead_temperature or "").lower() == "cold")
    )

    qualified_leads = sum(
        1
        for l in leads
        if (l.lead_status or "").lower() in ("qualified", "site_visit", "negotiation", "converted")
    )
    converted_leads = sum(1 for l in leads if (l.lead_status or "").lower() == "converted")
    lost_leads = sum(1 for l in leads if (l.lead_status or "").lower() == "lost")

    total_appointments = len(appointments)
    confirmed_appointments = sum(
        1 for a in appointments if (a.status or "").lower() in ("confirmed", "scheduled")
    )
    site_visits_scheduled = sum(
        1
        for a in appointments
        if (a.appointment_type or "site_visit") == "site_visit"
        and (a.status or "").lower() in ("confirmed", "scheduled", "rescheduled")
    )
    site_visits_completed = sum(
        1 for a in appointments if (a.status or "").lower() == "completed"
    )

    today_str = date.today().isoformat()
    overdue_followups = sum(
        1
        for f in followups
        if f.status == "missed" or (f.status == "pending" and f.scheduled_date < today_str)
    )

    avg_score = round(sum(l.lead_score for l in leads) / total_leads, 1) if total_leads > 0 else 0.0
    # Preserved Stage 2 formula for backward compatibility: confirmed appointments / total leads
    appt_conversion_rate = (
        round((confirmed_appointments / total_leads) * 100, 1) if total_leads > 0 else 0.0
    )
    lead_conversion_rate = (
        round((converted_leads / total_leads) * 100, 1) if total_leads > 0 else 0.0
    )

    pos = sum(1 for l in leads if l.sentiment == "Positive")
    neu = sum(1 for l in leads if l.sentiment == "Neutral")
    neg = sum(1 for l in leads if l.sentiment == "Negative")

    # Pipeline value calculations (active non-lost, non-converted leads)
    city_prices = _city_avg_price_map(db, agency_id)
    active_pipeline_value = 0.0
    weighted_pipeline_value = 0.0
    for l in leads:
        st = (l.lead_status or "").lower()
        if st in ("converted", "lost"):
            continue
        opp_val = _estimate_lead_opportunity_value(l, city_prices)
        if opp_val > 0:
            active_pipeline_value += opp_val
            # Estimate conversion probability smoothly from current score & stage
            stage_prob = {
                "new": 0.15,
                "contacted": 0.25,
                "qualified": 0.40,
                "site_visit": 0.58,
                "negotiation": 0.78,
            }.get(st, 0.20)
            est_prob = max(0.08, min(0.90, 0.5 * stage_prob + 0.5 * (l.lead_score / 100.0)))
            weighted_pipeline_value += opp_val * est_prob

    # Lead acquisition trend by week/month
    acq_map: Dict[str, Dict[str, Any]] = {}
    for l in sorted(leads, key=lambda x: x.created_at):
        month_key = l.created_at.strftime("%Y-%m")
        entry = acq_map.setdefault(
            month_key, {"period": month_key, "total_leads": 0, "converted": 0, "qualified": 0}
        )
        entry["total_leads"] += 1
        if (l.lead_status or "").lower() == "converted":
            entry["converted"] += 1
        if (l.lead_status or "").lower() in ("qualified", "site_visit", "negotiation", "converted"):
            entry["qualified"] += 1

    # Automated insights generation
    insights: List[InsightHighlight] = []
    if overdue_followups > 0:
        insights.append(
            InsightHighlight(
                category="Follow-up Bottleneck",
                title=f"{overdue_followups} Overdue Follow-up Task(s) Detected",
                detail="Clearing overdue buyer follow-ups prevents drop-off between qualification and site visits.",
                priority="high",
            )
        )
    if total_leads > 0:
        src_counts: Dict[str, Tuple[int, int]] = {}
        for l in leads:
            s = l.lead_source or "website"
            t, c = src_counts.get(s, (0, 0))
            src_counts[s] = (t + 1, c + (1 if l.lead_status == "converted" else 0))
        top_src = max(src_counts.items(), key=lambda kv: (kv[1][1], kv[1][0]))
        insights.append(
            InsightHighlight(
                category="Lead Source",
                title=f"Top Channel: {top_src[0].replace('_', ' ').title()}",
                detail=f"{top_src[1][0]} total inquiries and {top_src[1][1]} conversion(s) recorded.",
                priority="medium",
            )
        )
    if weighted_pipeline_value > 0:
        insights.append(
            InsightHighlight(
                category="Pipeline Forecast",
                title=f"Weighted Pipeline Estimate: ₹{weighted_pipeline_value:,.0f}",
                detail="Calculated from active non-converted leads using budget/inventory value × estimated probability.",
                priority="medium",
                is_estimate=True,
            )
        )

    recent: List[ActivityItem] = []
    for lead in sorted(leads, key=lambda x: x.updated_at, reverse=True)[:5]:
        recent.append(
            ActivityItem(
                id=f"lead_{lead.id}",
                type="lead",
                description=f"Lead updated: {lead.full_name or lead.name or f'Lead #{lead.id}'} ({lead.lead_category})",
                timestamp=lead.updated_at,
            )
        )
    for appt in sorted(appointments, key=lambda x: x.created_at, reverse=True)[:5]:
        recent.append(
            ActivityItem(
                id=f"appt_{appt.id}",
                type="appointment",
                description=f"Appointment {appt.status}: {appt.scheduled_date} at {appt.scheduled_time}",
                timestamp=appt.created_at,
            )
        )
    recent.sort(key=lambda item: item.timestamp, reverse=True)

    return AdvancedAnalyticsOverviewResponse(
        total_leads=total_leads,
        hot_leads=hot_leads,
        warm_leads=warm_leads,
        cold_leads=cold_leads,
        total_appointments=total_appointments,
        confirmed_appointments=confirmed_appointments,
        total_conversations=total_conversations,
        conversion_rate=appt_conversion_rate,
        average_lead_score=avg_score,
        sentiment_distribution=SentimentDistribution(positive=pos, neutral=neu, negative=neg),
        recent_activity=recent[:8],
        qualified_leads=qualified_leads,
        converted_leads=converted_leads,
        lost_leads=lost_leads,
        lead_conversion_rate=lead_conversion_rate,
        active_pipeline_value=round(active_pipeline_value, 2),
        weighted_pipeline_value=round(weighted_pipeline_value, 2),
        pipeline_is_estimate=True,
        overdue_followups=overdue_followups,
        site_visits_scheduled=site_visits_scheduled,
        site_visits_completed=site_visits_completed,
        acquisition_trends=list(acq_map.values()),
        insights=insights,
        date_range=date_meta,
    )


def get_sales_funnel(
    db: Session,
    agency_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    lead_source: Optional[str] = None,
    rep_id: Optional[int] = None,
) -> SalesFunnelResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    date_meta.applied_filters = {"city": city, "lead_source": lead_source, "rep_id": rep_id}

    leads = _filter_leads_query(
        db, agency_id, start_dt=start_dt, end_dt=end_dt, city=city, lead_source=lead_source, rep_id=rep_id
    ).all()
    total = len(leads)
    lead_ids = [l.id for l in leads]

    if not leads:
        empty_stages = [
            FunnelStageItem(stage=st, label=lbl, count=0, conversion_from_previous_pct=0.0, drop_off_pct=0.0)
            for st, lbl in [
                ("new", "New Inquiry"),
                ("contacted", "Contacted"),
                ("qualified", "Qualified"),
                ("shortlisted", "Property Shortlisted"),
                ("site_visit_scheduled", "Site Visit Scheduled"),
                ("site_visit_completed", "Site Visit Completed"),
                ("negotiation", "Negotiation"),
                ("converted", "Converted"),
                ("lost", "Lost"),
            ]
        ]
        return SalesFunnelResponse(
            total_leads=0,
            overall_conversion_rate=0.0,
            stages=empty_stages,
            methodology_note="No leads found in selected agency/date range.",
            date_range=date_meta,
        )

    activities = (
        db.query(LeadActivity)
        .filter(LeadActivity.agency_id == agency_id, LeadActivity.lead_id.in_(lead_ids))
        .order_by(LeadActivity.created_at.asc())
        .all()
    )
    appointments = (
        db.query(Appointment)
        .filter(Appointment.agency_id == agency_id, Appointment.lead_id.in_(lead_ids))
        .all()
    )
    summaries = db.query(CallSummary).filter(CallSummary.lead_id.in_(lead_ids)).all()

    acts_by_lead: Dict[int, List[LeadActivity]] = {}
    for a in activities:
        acts_by_lead.setdefault(a.lead_id, []).append(a)
    appts_by_lead: Dict[int, List[Appointment]] = {}
    for ap in appointments:
        appts_by_lead.setdefault(ap.lead_id, []).append(ap)
    summs_by_lead: Dict[int, List[CallSummary]] = {}
    for sm in summaries:
        if sm.lead_id:
            summs_by_lead.setdefault(sm.lead_id, []).append(sm)

    # Track stage attainment using real CRM status history + activities + appointments
    stage_order = [
        ("new", "New Inquiry"),
        ("contacted", "Contacted"),
        ("qualified", "Qualified"),
        ("shortlisted", "Property Shortlisted"),
        ("site_visit_scheduled", "Site Visit Scheduled"),
        ("site_visit_completed", "Site Visit Completed"),
        ("negotiation", "Negotiation"),
        ("converted", "Converted"),
    ]
    stage_counts: Dict[str, int] = {k: 0 for k, _ in stage_order}
    stage_counts["lost"] = 0

    # Calculate actual stage duration hours ONLY where real transition timestamps exist
    stage_durations: Dict[str, List[float]] = {k: [] for k, _ in stage_order}

    status_rank = {
        "new": 0,
        "contacted": 1,
        "qualified": 2,
        "site_visit": 4,
        "negotiation": 6,
        "converted": 7,
    }

    for l in leads:
        st = (l.lead_status or "new").lower()
        l_acts = acts_by_lead.get(l.id, [])
        l_appts = appts_by_lead.get(l.id, [])
        l_summs = summs_by_lead.get(l.id, [])

        # Determine reached status stages from both status_changed history and current state
        reached = {"new"}
        if st in status_rank:
            for k, r in status_rank.items():
                if r <= status_rank[st]:
                    reached.add(k)

        status_transitions: List[Tuple[str, datetime]] = [("new", _ensure_aware(l.created_at) or datetime.now(timezone.utc))]
        for a in l_acts:
            if a.activity_type == "status_changed":
                try:
                    det = json.loads(a.details_json or "{}")
                    new_s = (det.get("new_status") or "").lower()
                    if new_s:
                        reached.add(new_s)
                        if a.created_at:
                            status_transitions.append((new_s, _ensure_aware(a.created_at)))
                except Exception:
                    pass
            elif a.activity_type in ("note_added", "followup_completed"):
                reached.add("contacted")
            elif a.activity_type == "property_matches_computed":
                reached.add("shortlisted")

        # Shortlisting check: matched properties computed, product_interest, or properties discussed in summary
        if l.product_interest or any(sm.properties_discussed_json and sm.properties_discussed_json != "[]" for sm in l_summs):
            reached.add("shortlisted")
        elif any(x in reached for x in ("site_visit", "negotiation", "converted")):
            reached.add("shortlisted")

        has_visit_sched = any(ap.status in ACTIVE_APPT_STATUSES or ap.status in COMPLETED_APPT_STATUSES for ap in l_appts)
        has_visit_comp = any(ap.status in COMPLETED_APPT_STATUSES for ap in l_appts)
        if has_visit_sched or st in ("site_visit", "negotiation", "converted"):
            reached.add("site_visit_scheduled")
        if has_visit_comp or st in ("negotiation", "converted"):
            reached.add("site_visit_completed")

        for k, _ in stage_order:
            if k in reached:
                stage_counts[k] += 1
        if st == "lost":
            stage_counts["lost"] += 1

        # Compute actual observed transition durations where multiple timestamped transitions exist
        status_transitions.sort(key=lambda x: x[1])
        for idx in range(len(status_transitions) - 1):
            st_name, t_start = status_transitions[idx]
            _, t_end = status_transitions[idx + 1]
            diff_hrs = max(0.0, (t_end - t_start).total_seconds() / 3600.0)
            mapped_stage = "site_visit_scheduled" if st_name == "site_visit" else st_name
            if mapped_stage in stage_durations:
                stage_durations[mapped_stage].append(diff_hrs)

    funnel_items: List[FunnelStageItem] = []
    prev_count = total
    biggest_drop_stage: Optional[str] = None
    biggest_drop_val = -1.0

    for idx, (st_key, st_label) in enumerate(stage_order):
        cnt = stage_counts[st_key]
        if idx == 0:
            conv_pct = 100.0 if total > 0 else 0.0
            drop_pct = 0.0
        else:
            conv_pct = round((cnt / prev_count) * 100.0, 1) if prev_count > 0 else 0.0
            drop_pct = round(max(0.0, 100.0 - conv_pct), 1) if prev_count > 0 else 0.0
            if drop_pct > biggest_drop_val and prev_count > 0:
                biggest_drop_val = drop_pct
                biggest_drop_stage = st_label

        durs = stage_durations.get(st_key, [])
        avg_hrs = round(sum(durs) / len(durs), 1) if durs else None
        funnel_items.append(
            FunnelStageItem(
                stage=st_key,
                label=st_label,
                count=cnt,
                conversion_from_previous_pct=conv_pct,
                drop_off_pct=drop_pct,
                avg_hours_in_stage=avg_hrs,
                duration_sample_count=len(durs),
            )
        )
        prev_count = cnt

    # Append Lost stage cleanly
    funnel_items.append(
        FunnelStageItem(
            stage="lost",
            label="Lost",
            count=stage_counts["lost"],
            conversion_from_previous_pct=round((stage_counts["lost"] / total) * 100.0, 1) if total > 0 else 0.0,
            drop_off_pct=0.0,
            avg_hours_in_stage=None,
            duration_sample_count=0,
        )
    )

    # Monthly & Weekly trends
    monthly_map: Dict[str, FunnelTrendPoint] = {}
    weekly_map: Dict[str, FunnelTrendPoint] = {}
    for l in sorted(leads, key=lambda x: x.created_at):
        m_key = l.created_at.strftime("%Y-%m")
        w_key = l.created_at.strftime("%Y-W%W")
        for bucket_map, key in ((monthly_map, m_key), (weekly_map, w_key)):
            pt = bucket_map.setdefault(key, FunnelTrendPoint(period=key))
            pt.new_inquiries += 1
            st = (l.lead_status or "").lower()
            if st in ("contacted", "qualified", "site_visit", "negotiation", "converted"):
                pt.contacted += 1
            if st in ("qualified", "site_visit", "negotiation", "converted"):
                pt.qualified += 1
            if st in ("site_visit", "negotiation", "converted"):
                pt.site_visits += 1
            if st == "converted":
                pt.converted += 1
            if st == "lost":
                pt.lost += 1

    overall_conv = round((stage_counts["converted"] / total) * 100.0, 1) if total > 0 else 0.0

    return SalesFunnelResponse(
        total_leads=total,
        overall_conversion_rate=overall_conv,
        biggest_drop_off_stage=biggest_drop_stage,
        stages=funnel_items,
        weekly_trends=list(weekly_map.values())[-12:],
        monthly_trends=list(monthly_map.values())[-12:],
        methodology_note=(
            "Funnel counts reflect observed CRM stages, LeadActivity transitions, and site visit appointments. "
            "Stage durations are computed strictly from logged status_changed activity timestamps without synthetic inference."
        ),
        date_range=date_meta,
    )


def get_conversion_analytics(
    db: Session,
    agency_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    lead_source: Optional[str] = None,
    rep_id: Optional[int] = None,
) -> ConversionAnalyticsResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    leads = _filter_leads_query(
        db, agency_id, start_dt=start_dt, end_dt=end_dt, city=city, lead_source=lead_source, rep_id=rep_id
    ).all()

    total = len(leads)
    converted = [l for l in leads if (l.lead_status or "").lower() == "converted"]
    lost = [l for l in leads if (l.lead_status or "").lower() == "lost"]
    active = total - len(converted) - len(lost)

    # Calculate average days to convert using converted_at or updated_at for converted leads
    days_list: List[float] = []
    for l in converted:
        end_ts = _ensure_aware(l.converted_at) or _ensure_aware(l.updated_at)
        start_ts = _ensure_aware(l.created_at)
        if end_ts and start_ts and end_ts >= start_ts:
            days_list.append((end_ts - start_ts).total_seconds() / 86400.0)
    avg_days = round(sum(days_list) / len(days_list), 1) if days_list else None

    trends_map: Dict[str, Dict[str, int]] = {}
    for l in sorted(leads, key=lambda x: x.created_at):
        m = l.created_at.strftime("%Y-%m")
        b = trends_map.setdefault(m, {"total": 0, "converted": 0, "lost": 0})
        b["total"] += 1
        st = (l.lead_status or "").lower()
        if st == "converted":
            b["converted"] += 1
        elif st == "lost":
            b["lost"] += 1

    trend_points = [
        ConversionTrendPoint(
            period=k,
            total_leads=v["total"],
            converted_leads=v["converted"],
            lost_leads=v["lost"],
            conversion_rate=round((v["converted"] / v["total"]) * 100.0, 1) if v["total"] > 0 else 0.0,
        )
        for k, v in trends_map.items()
    ]

    overall_rate = round((len(converted) / total) * 100.0, 1) if total > 0 else 0.0
    return ConversionAnalyticsResponse(
        total_leads=total,
        converted_leads=len(converted),
        lost_leads=len(lost),
        active_leads=active,
        overall_conversion_rate=overall_rate,
        avg_days_to_convert=avg_days,
        trends=trend_points,
        date_range=date_meta,
    )


def get_lead_source_analytics(
    db: Session,
    agency_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    rep_id: Optional[int] = None,
) -> LeadSourceAnalyticsResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    leads = _filter_leads_query(
        db, agency_id, start_dt=start_dt, end_dt=end_dt, city=city, rep_id=rep_id
    ).all()

    by_source: Dict[str, List[Lead]] = {}
    for l in leads:
        src = (l.lead_source or "website").strip().lower()
        by_source.setdefault(src, []).append(l)

    items: List[LeadSourcePerformanceItem] = []
    for src, group in by_source.items():
        tot = len(group)
        qual = sum(1 for l in group if (l.lead_status or "").lower() in ("qualified", "site_visit", "negotiation", "converted"))
        sv = sum(1 for l in group if (l.lead_status or "").lower() in ("site_visit", "negotiation", "converted"))
        conv = sum(1 for l in group if (l.lead_status or "").lower() == "converted")
        rate = round((conv / tot) * 100.0, 1) if tot > 0 else 0.0
        avg_sc = round(sum(l.lead_score for l in group) / tot, 1) if tot > 0 else 0.0
        items.append(
            LeadSourcePerformanceItem(
                source=src,
                total_leads=tot,
                qualified_leads=qual,
                site_visit_leads=sv,
                converted_leads=conv,
                conversion_rate=rate,
                avg_lead_score=avg_sc,
            )
        )

    items.sort(key=lambda x: (x.conversion_rate, x.total_leads), reverse=True)
    best_src = items[0].source if items else None
    return LeadSourceAnalyticsResponse(sources=items, best_performing_source=best_src, date_range=date_meta)


def get_representative_performance(
    db: Session,
    agency_id: int,
    user_role: str,
    user_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    target_rep_id: Optional[int] = None,
) -> RepPerformanceResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    today_str = date.today().isoformat()

    # Strict RBAC enforcement
    if user_role == "sales_rep":
        reps = db.query(User).filter(User.agency_id == agency_id, User.id == user_id).all()
        rbac_scope = "self_only"
    else:
        rep_q = db.query(User).filter(User.agency_id == agency_id)
        if target_rep_id is not None:
            rep_q = rep_q.filter(User.id == target_rep_id)
        reps = rep_q.all()
        rbac_scope = "agency_wide"

    rep_ids = [r.id for r in reps]
    leads_q = _filter_leads_query(db, agency_id, start_dt=start_dt, end_dt=end_dt)
    if rep_ids:
        leads_q = leads_q.filter(Lead.assigned_rep_id.in_(rep_ids))
    else:
        leads_q = leads_q.filter(Lead.id == -1)
    leads = leads_q.all()
    lead_ids = [l.id for l in leads]

    fu_q = db.query(FollowUp).filter(FollowUp.agency_id == agency_id)
    if rep_ids:
        fu_q = fu_q.filter(FollowUp.assigned_rep_id.in_(rep_ids))
    if start_dt:
        fu_q = fu_q.filter(FollowUp.created_at >= start_dt)
    if end_dt:
        fu_q = fu_q.filter(FollowUp.created_at <= end_dt)
    followups = fu_q.all()

    appt_q = db.query(Appointment).filter(Appointment.agency_id == agency_id)
    if rep_ids:
        appt_q = appt_q.filter(Appointment.assigned_rep_id.in_(rep_ids))
    if start_dt:
        appt_q = appt_q.filter(Appointment.created_at >= start_dt)
    if end_dt:
        appt_q = appt_q.filter(Appointment.created_at <= end_dt)
    appointments = appt_q.all()

    acts_by_lead: Dict[int, List[LeadActivity]] = {}
    if lead_ids:
        acts = (
            db.query(LeadActivity)
            .filter(
                LeadActivity.agency_id == agency_id,
                LeadActivity.lead_id.in_(lead_ids),
                LeadActivity.activity_type.in_(["status_changed", "note_added", "followup_completed"]),
            )
            .order_by(LeadActivity.created_at.asc())
            .all()
        )
        for act in acts:
            acts_by_lead.setdefault(act.lead_id, []).append(act)

    rep_items: List[RepPerformanceItem] = []
    for r in reps:
        r_leads = [l for l in leads if l.assigned_rep_id == r.id]
        r_fus = [f for f in followups if f.assigned_rep_id == r.id]
        r_appts = [a for a in appointments if a.assigned_rep_id == r.id]

        assigned_cnt = len(r_leads)
        contacted_cnt = sum(
            1
            for l in r_leads
            if (l.lead_status or "").lower() in ("contacted", "qualified", "site_visit", "negotiation", "converted")
        )
        qual_cnt = sum(
            1
            for l in r_leads
            if (l.lead_status or "").lower() in ("qualified", "site_visit", "negotiation", "converted")
        )
        conv_cnt = sum(1 for l in r_leads if (l.lead_status or "").lower() == "converted")
        conv_rate = round((conv_cnt / assigned_cnt) * 100.0, 1) if assigned_cnt > 0 else 0.0

        fu_comp = sum(1 for f in r_fus if f.status == "completed")
        fu_overdue = sum(
            1 for f in r_fus if f.status == "missed" or (f.status == "pending" and f.scheduled_date < today_str)
        )

        sv_sched = sum(
            1
            for a in r_appts
            if (a.appointment_type or "site_visit") == "site_visit" and a.status in ACTIVE_APPT_STATUSES
        )
        sv_comp = sum(
            1
            for a in r_appts
            if (a.appointment_type or "site_visit") == "site_visit" and a.status in COMPLETED_APPT_STATUSES
        )

        # Response time calculation only where real follow-up/note/status timestamps exist after lead creation
        resp_hours: List[float] = []
        for l in r_leads:
            l_created = _ensure_aware(l.created_at)
            first_resp_dt: Optional[datetime] = None
            for act in acts_by_lead.get(l.id, []):
                act_ts = _ensure_aware(act.created_at)
                if act_ts and l_created and act_ts > l_created:
                    first_resp_dt = act_ts
                    break
            if first_resp_dt and l_created:
                resp_hours.append((first_resp_dt - l_created).total_seconds() / 3600.0)

        avg_resp = round(sum(resp_hours) / len(resp_hours), 1) if resp_hours else None

        rep_items.append(
            RepPerformanceItem(
                rep_id=r.id,
                rep_name=r.name,
                rep_email=r.email,
                role=r.role,
                leads_assigned=assigned_cnt,
                leads_contacted=contacted_cnt,
                qualified_leads=qual_cnt,
                followups_completed=fu_comp,
                overdue_followups=fu_overdue,
                site_visits_scheduled=sv_sched,
                site_visits_completed=sv_comp,
                converted_leads=conv_cnt,
                conversion_rate=conv_rate,
                avg_response_hours=avg_resp,
                response_sample_count=len(resp_hours),
            )
        )

    rep_items.sort(key=lambda x: (x.converted_leads, x.conversion_rate, x.followups_completed), reverse=True)

    tot_assigned = sum(x.leads_assigned for x in rep_items)
    tot_conv = sum(x.converted_leads for x in rep_items)
    team_summary = TeamPerformanceSummary(
        total_reps=len(rep_items),
        total_assigned_leads=tot_assigned,
        total_converted_leads=tot_conv,
        team_conversion_rate=round((tot_conv / tot_assigned) * 100.0, 1) if tot_assigned > 0 else 0.0,
        total_followups_completed=sum(x.followups_completed for x in rep_items),
        total_overdue_followups=sum(x.overdue_followups for x in rep_items),
        total_site_visits_scheduled=sum(x.site_visits_scheduled for x in rep_items),
        total_site_visits_completed=sum(x.site_visits_completed for x in rep_items),
    )

    # Activity trend by date across followups + appointments
    trend_map: Dict[str, Dict[str, Any]] = {}
    for f in followups:
        d = f.scheduled_date
        b = trend_map.setdefault(d, {"date": d, "followups_completed": 0, "site_visits": 0})
        if f.status == "completed":
            b["followups_completed"] += 1
    for a in appointments:
        d = a.scheduled_date
        b = trend_map.setdefault(d, {"date": d, "followups_completed": 0, "site_visits": 0})
        b["site_visits"] += 1

    return RepPerformanceResponse(
        representatives=rep_items,
        team_summary=team_summary,
        activity_trends=sorted(trend_map.values(), key=lambda x: x["date"])[-14:],
        rbac_scope=rbac_scope,
        limitation_note=(
            "Representative comparison depends on assigned lead volume and logged CRM timestamps. "
            "Sales reps with small lead counts or unlogged external calls should not be ranked solely on conversion rate."
        ),
        date_range=date_meta,
    )


def get_property_demand(
    db: Session,
    agency_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    locality: Optional[str] = None,
    property_type: Optional[str] = None,
    min_budget: Optional[float] = None,
    max_budget: Optional[float] = None,
) -> PropertyDemandResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    date_meta.applied_filters = {
        "city": city,
        "locality": locality,
        "property_type": property_type,
        "min_budget": min_budget,
        "max_budget": max_budget,
    }

    leads_q = _filter_leads_query(db, agency_id, start_dt=start_dt, end_dt=end_dt, city=city)
    if locality and locality.lower() != "all":
        leads_q = leads_q.filter(Lead.preferred_locality.ilike(f"%{locality}%"))
    if property_type and property_type.lower() != "all":
        leads_q = leads_q.filter(Lead.preferred_property_type.ilike(property_type))
    if min_budget is not None:
        leads_q = leads_q.filter((Lead.budget_max >= min_budget) | (Lead.budget_min >= min_budget))
    if max_budget is not None:
        leads_q = leads_q.filter((Lead.budget_min <= max_budget) | (Lead.budget_max <= max_budget))
    leads = leads_q.all()

    prop_q = db.query(Property).filter(Property.agency_id == agency_id)
    if city and city.lower() != "all":
        prop_q = prop_q.filter(Property.city.ilike(city))
    if locality and locality.lower() != "all":
        prop_q = prop_q.filter(Property.locality.ilike(f"%{locality}%"))
    if property_type and property_type.lower() != "all":
        prop_q = prop_q.filter(Property.property_type.ilike(property_type))
    if min_budget is not None:
        prop_q = prop_q.filter(Property.price >= min_budget)
    if max_budget is not None:
        prop_q = prop_q.filter(Property.price <= max_budget)
    properties = prop_q.all()

    verified_count = sum(1 for p in properties if not p.is_demo)
    demo_count = sum(1 for p in properties if p.is_demo)

    # 1. City & Locality Demand vs Verified/Demo Inventory
    city_map: Dict[str, LocationDemandItem] = {}
    loc_map: Dict[str, LocationDemandItem] = {}

    for l in leads:
        if l.preferred_city:
            ck = l.preferred_city.strip()
            item = city_map.setdefault(ck, LocationDemandItem(name=ck))
            item.buyer_requests += 1
        if l.preferred_locality:
            lk = l.preferred_locality.strip()
            item = loc_map.setdefault(lk, LocationDemandItem(name=lk, city=l.preferred_city))
            item.buyer_requests += 1

    for p in properties:
        if p.property_status == "Available":
            ck = p.city.strip()
            c_item = city_map.setdefault(ck, LocationDemandItem(name=ck))
            if p.is_demo:
                c_item.available_demo_inventory += 1
            else:
                c_item.available_verified_inventory += 1

            lk = p.locality.strip()
            l_item = loc_map.setdefault(lk, LocationDemandItem(name=lk, city=p.city))
            if p.is_demo:
                l_item.available_demo_inventory += 1
            else:
                l_item.available_verified_inventory += 1

    top_cities = sorted(city_map.values(), key=lambda x: x.buyer_requests, reverse=True)[:10]
    top_localities = sorted(loc_map.values(), key=lambda x: x.buyer_requests, reverse=True)[:10]

    # 2. Property Type & BHK Demand
    ptype_map: Dict[str, CategoryCountItem] = {}
    bhk_map: Dict[str, CategoryCountItem] = {}
    for l in leads:
        if l.preferred_property_type:
            pt = l.preferred_property_type.strip()
            ptype_map.setdefault(pt, CategoryCountItem(name=pt)).buyer_requests += 1
        if l.preferred_bhk:
            b = l.preferred_bhk.strip()
            bhk_map.setdefault(b, CategoryCountItem(name=b)).buyer_requests += 1
    for p in properties:
        if p.property_status == "Available":
            pt = p.property_type.strip()
            ptype_map.setdefault(pt, CategoryCountItem(name=pt)).available_inventory += 1
            if p.bhk:
                b = p.bhk.strip()
                bhk_map.setdefault(b, CategoryCountItem(name=b)).available_inventory += 1

    # 3. Budget Distribution Buckets
    buckets = [
        BudgetBucketItem(label="Under ₹75 L", min_value=0, max_value=7_500_000),
        BudgetBucketItem(label="₹75 L - ₹1.5 Cr", min_value=7_500_000, max_value=15_000_000),
        BudgetBucketItem(label="₹1.5 Cr - ₹3 Cr", min_value=15_000_000, max_value=30_000_000),
        BudgetBucketItem(label="₹3 Cr+", min_value=30_000_000, max_value=None),
    ]
    for l in leads:
        mid = None
        if l.budget_min is not None and l.budget_max is not None:
            mid = (l.budget_min + l.budget_max) / 2.0
        elif l.budget_max is not None:
            mid = l.budget_max
        elif l.budget_min is not None:
            mid = l.budget_min
        if mid is not None:
            for bk in buckets:
                if mid >= bk.min_value and (bk.max_value is None or mid < bk.max_value):
                    bk.buyer_count += 1
                    break
    for p in properties:
        price = float(p.price)
        for bk in buckets:
            if price >= bk.min_value and (bk.max_value is None or price < bk.max_value):
                bk.property_count += 1
                break

    # 4. Property-level interest, matches, site visits & conversion gaps
    appts = db.query(Appointment).filter(Appointment.agency_id == agency_id, Appointment.property_id.isnot(None)).all()
    visits_by_prop: Dict[int, List[Appointment]] = {}
    for a in appts:
        if a.property_id:
            visits_by_prop.setdefault(a.property_id, []).append(a)

    lead_status_map = {l.id: (l.lead_status or "").lower() for l in leads}

    prop_highlights: List[PropertyDemandHighlight] = []
    for p in properties:
        match_cnt = 0
        for l in leads:
            if calculate_buyer_property_match(l, p).match_score >= 60:
                match_cnt += 1
        p_appts = visits_by_prop.get(p.id, [])
        sv_cnt = sum(1 for a in p_appts if (a.status or "").lower() != "cancelled")
        conv_cnt = len({a.lead_id for a in p_appts if lead_status_map.get(a.lead_id) == "converted"})
        interest_score = match_cnt * 2 + sv_cnt * 5 + conv_cnt * 10
        tag = "High Demand" if interest_score >= 6 else None
        prop_highlights.append(
            PropertyDemandHighlight(
                property_id=p.id,
                property_title=p.property_title,
                project_name=p.project_name,
                city=p.city,
                locality=p.locality,
                bhk=p.bhk,
                price=float(p.price),
                is_demo=p.is_demo,
                matched_leads_count=match_cnt,
                discussed_count=0,
                site_visits_count=sv_cnt,
                converted_count=conv_cnt,
                interest_score=interest_score,
                insight_tag=tag,
            )
        )

    high_demand = sorted([h for h in prop_highlights if h.interest_score > 0], key=lambda x: x.interest_score, reverse=True)[:8]
    high_matches_low_visits = sorted(
        [h for h in prop_highlights if h.matched_leads_count >= 2 and h.site_visits_count == 0],
        key=lambda x: x.matched_leads_count,
        reverse=True,
    )[:6]
    visits_low_conv = sorted(
        [h for h in prop_highlights if h.site_visits_count >= 1 and h.converted_count == 0],
        key=lambda x: x.site_visits_count,
        reverse=True,
    )[:6]

    return PropertyDemandResponse(
        top_cities=top_cities,
        top_localities=top_localities,
        property_type_distribution=sorted(ptype_map.values(), key=lambda x: x.buyer_requests, reverse=True),
        bhk_demand=sorted(bhk_map.values(), key=lambda x: x.buyer_requests, reverse=True),
        budget_distribution=buckets,
        high_demand_properties=high_demand,
        high_matches_low_visits=high_matches_low_visits,
        visits_low_conversion=visits_low_conv,
        inventory_breakdown={"verified_listings": verified_count, "demo_listings": demo_count},
        methodology_note=(
            "Demand signals reflect internal buyer lead inquiries, preference matching scores, and site visits within this agency—not external market statistics. "
            "Verified inventory and Demo inventory are explicitly distinguished."
        ),
        date_range=date_meta,
    )


def get_revenue_forecast(
    db: Session,
    agency_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    rep_id: Optional[int] = None,
) -> RevenueForecastResponse:
    start_dt, end_dt, date_meta = _parse_date_range(start_date, end_date)
    date_meta.applied_filters = {"city": city, "rep_id": rep_id}

    leads = _filter_leads_query(
        db, agency_id, start_dt=start_dt, end_dt=end_dt, city=city, rep_id=rep_id
    ).all()
    city_prices = _city_avg_price_map(db, agency_id)

    converted_deal_value = 0.0
    converted_with_value = 0
    total_converted = 0
    potential_pipeline_value = 0.0
    weighted_pipeline_value = 0.0
    eligible_active = 0
    forecasted_conversions = 0.0

    monthly_map: Dict[str, MonthlyPipelineTrendPoint] = {}

    for l in sorted(leads, key=lambda x: x.created_at):
        st = (l.lead_status or "").lower()
        m_key = l.created_at.strftime("%Y-%m")
        pt = monthly_map.setdefault(m_key, MonthlyPipelineTrendPoint(month=m_key))

        if st == "converted":
            total_converted += 1
            pt.converted_count += 1
            if l.deal_value is not None and l.deal_value > 0:
                converted_deal_value += float(l.deal_value)
                converted_with_value += 1
                pt.converted_value += float(l.deal_value)
        elif st != "lost":
            opp_val = _estimate_lead_opportunity_value(l, city_prices)
            stage_prob = {
                "new": 0.12,
                "contacted": 0.22,
                "qualified": 0.38,
                "site_visit": 0.55,
                "negotiation": 0.75,
            }.get(st, 0.18)
            est_prob = max(0.05, min(0.90, 0.55 * stage_prob + 0.45 * (l.lead_score / 100.0)))
            forecasted_conversions += est_prob
            if opp_val > 0:
                eligible_active += 1
                potential_pipeline_value += opp_val
                w_val = opp_val * est_prob
                weighted_pipeline_value += w_val
                pt.active_opportunities += 1
                pt.potential_pipeline_value += opp_val
                pt.weighted_pipeline_value += w_val

    for pt in monthly_map.values():
        pt.converted_value = round(pt.converted_value, 2)
        pt.potential_pipeline_value = round(pt.potential_pipeline_value, 2)
        pt.weighted_pipeline_value = round(pt.weighted_pipeline_value, 2)

    return RevenueForecastResponse(
        converted_deal_value=round(converted_deal_value, 2),
        converted_deals_with_recorded_value=converted_with_value,
        total_converted_deals=total_converted,
        potential_pipeline_value=round(potential_pipeline_value, 2),
        weighted_pipeline_value=round(weighted_pipeline_value, 2),
        eligible_active_leads=eligible_active,
        forecasted_conversions=round(forecasted_conversions, 1),
        estimated_future_sales_value=round(weighted_pipeline_value, 2),
        monthly_trends=list(monthly_map.values())[-12:],
        assumptions=[
            "Confirmed revenue only counts leads marked 'converted' that have an explicit recorded deal_value (property asking prices are never treated as confirmed revenue).",
            "Potential pipeline sums deduplicated active (non-converted, non-lost) leads using stated budget midpoint or city inventory average when budget is missing.",
            "Weighted pipeline value = Sum of (eligible active lead value × estimated conversion probability).",
            "Forecasted conversions sum individual estimated probabilities across open pipeline leads.",
        ],
        is_estimate=True,
        date_range=date_meta,
    )


def generate_ai_insights(
    db: Session,
    agency_id: int,
    user_role: str,
    user_id: int,
    question: str,
    gemini_client: Optional[GeminiClientWrapper] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    city: Optional[str] = None,
    lead_source: Optional[str] = None,
    rep_id: Optional[int] = None,
) -> AIInsightsResponse:
    """
    Retrieve real database analytics across Phase 8 services, provide them as structured
    context to Gemini (or deterministic grounded synthesizer if offline), and return accurate answers.
    """
    overview = get_advanced_overview(
        db,
        agency_id=agency_id,
        start_date=start_date,
        end_date=end_date,
        city=city,
        lead_source=lead_source,
        rep_id=rep_id,
        user_role=user_role,
        user_id=user_id,
    )
    funnel = get_sales_funnel(
        db, agency_id=agency_id, start_date=start_date, end_date=end_date, city=city, lead_source=lead_source
    )
    reps = get_representative_performance(
        db, agency_id=agency_id, user_role=user_role, user_id=user_id, start_date=start_date, end_date=end_date
    )
    demand = get_property_demand(
        db, agency_id=agency_id, start_date=start_date, end_date=end_date, city=city
    )
    forecast = get_revenue_forecast(
        db, agency_id=agency_id, start_date=start_date, end_date=end_date, city=city
    )
    intel_list = intelligence_service.list_leads_intelligence(
        db,
        agency_id=agency_id,
        assigned_rep_id=user_id if user_role == "sales_rep" else rep_id,
        page=1,
        page_size=5,
        sort_by="score",
        sort_order="desc",
    )

    metrics_context: Dict[str, Any] = {
        "rbac_scope": reps.rbac_scope,
        "overview": {
            "total_leads": overview.total_leads,
            "hot_leads": overview.hot_leads,
            "qualified_leads": overview.qualified_leads,
            "converted_leads": overview.converted_leads,
            "lead_conversion_rate_pct": overview.lead_conversion_rate,
            "overdue_followups": overview.overdue_followups,
            "site_visits_scheduled": overview.site_visits_scheduled,
        },
        "top_priority_leads": [
            {
                "lead_id": item.lead_id,
                "name": item.lead_name,
                "score": item.score,
                "category": item.category,
                "conversion_probability_pct": item.conversion_prediction.percentage,
                "is_estimate": item.conversion_prediction.is_estimate,
                "overdue_followups": item.engagement_indicators.overdue_followups,
                "next_action": item.recommended_next_action,
            }
            for item in intel_list.items[:5]
        ],
        "segment_counts": intel_list.segment_counts,
        "biggest_funnel_drop_off": funnel.biggest_drop_off_stage,
        "top_cities": [{"city": c.name, "buyer_requests": c.buyer_requests} for c in demand.top_cities[:3]],
        "top_localities": [
            {"locality": l.name, "city": l.city, "buyer_requests": l.buyer_requests}
            for l in demand.top_localities[:3]
        ],
        "high_demand_properties": [
            {"title": p.property_title, "city": p.city, "is_demo": p.is_demo, "matches": p.matched_leads_count, "visits": p.site_visits_count}
            for p in demand.high_demand_properties[:3]
        ],
        "representatives": [
            {
                "rep_name": r.rep_name,
                "leads_assigned": r.leads_assigned,
                "converted_leads": r.converted_leads,
                "conversion_rate_pct": r.conversion_rate,
                "followups_completed": r.followups_completed,
                "overdue_followups": r.overdue_followups,
            }
            for r in reps.representatives[:5]
        ],
        "forecast_estimates": {
            "confirmed_deal_value_inr": forecast.converted_deal_value,
            "potential_pipeline_value_inr": forecast.potential_pipeline_value,
            "weighted_pipeline_value_inr": forecast.weighted_pipeline_value,
            "forecasted_conversions": forecast.forecasted_conversions,
        },
    }

    recommended_actions: List[str] = []
    if overview.overdue_followups > 0:
        recommended_actions.append(f"Clear {overview.overdue_followups} overdue follow-up task(s) in /followups.")
    if intel_list.segment_counts.get("high_priority", 0) > 0:
        top_lead = intel_list.items[0]
        recommended_actions.append(f"Prioritize outreach to {top_lead.lead_name} (Score {top_lead.score}/100): {top_lead.recommended_next_action}")
    if funnel.biggest_drop_off_stage:
        recommended_actions.append(f"Review conversion friction before '{funnel.biggest_drop_off_stage}' stage.")
    if not recommended_actions:
        recommended_actions.append("Continue qualifying active leads and recording site visit outcomes.")

    answer_text = ""
    generated_by = "deterministic_backend_analytics"

    if gemini_client and gemini_client.settings.is_gemini_configured:
        try:
            prompt = (
                "You are the PropNexa AI Business Intelligence Analyst.\n"
                "Answer the user's question strictly using ONLY the verified database metrics and clearly labeled estimates below.\n"
                "NEVER invent any numbers, names, or percentages not present in the JSON context.\n"
                "Clearly state whether figures are measured counts/values vs rule-based/forecast estimates.\n\n"
                f"User Role Scope: {reps.rbac_scope}\n"
                f"Date Filter: {start_date or 'All time'} to {end_date or 'Present'}\n"
                f"User Question: {question}\n\n"
                f"Verified Analytics Context:\n{json.dumps(metrics_context, indent=2)}"
            )
            answer_text = gemini_client.generate_text(prompt=prompt)
            generated_by = "gemini_with_grounded_analytics"
        except Exception:
            answer_text = ""

    if not answer_text:
        # Deterministic grounded synthesis using exact DB numbers
        parts: List[str] = [
            f"Based on measured CRM records ({overview.date_range.start_date or 'All time'} to {overview.date_range.end_date or 'Present'}), your workspace tracks **{overview.total_leads} total leads** ({overview.hot_leads} HOT, {overview.qualified_leads} qualified, {overview.converted_leads} converted — {overview.lead_conversion_rate}% lead conversion rate)."
        ]
        q_lower = question.lower()
        if "priorit" in q_lower or "today" in q_lower or "lead" in q_lower:
            if intel_list.items:
                top_names = ", ".join(f"{it.lead_name} ({it.score}/100, {it.conversion_prediction.percentage}% est. conversion)" for it in intel_list.items[:3])
                parts.append(f"Top priority leads right now: {top_names}.")
            if overview.overdue_followups > 0:
                parts.append(f"Attention needed: **{overview.overdue_followups} follow-up(s)** are currently overdue.")
        if "rep" in q_lower or "team" in q_lower or "perform" in q_lower:
            if reps.representatives:
                rep_str = "; ".join(f"{r.rep_name}: {r.converted_leads}/{r.leads_assigned} converted ({r.conversion_rate}%)" for r in reps.representatives[:3])
                parts.append(f"Representative performance ({reps.rbac_scope}): {rep_str}.")
        if "localit" in q_lower or "demand" in q_lower or "city" in q_lower or "propert" in q_lower:
            if demand.top_localities:
                loc_str = ", ".join(f"{l.name} ({l.buyer_requests} requests)" for l in demand.top_localities[:3])
                parts.append(f"Highest internal buyer demand localities: {loc_str}.")
            if demand.high_demand_properties:
                prop_str = ", ".join(f"{p.property_title} ({p.matched_leads_count} matches, {p.site_visits_count} visits)" for p in demand.high_demand_properties[:2])
                parts.append(f"High-interest properties: {prop_str}.")
        if "revenue" in q_lower or "forecast" in q_lower or "pipeline" in q_lower or len(parts) == 1:
            parts.append(
                f"Estimated active pipeline stands at **₹{forecast.potential_pipeline_value:,.0f}** with an estimated weighted pipeline of **₹{forecast.weighted_pipeline_value:,.0f}** ({forecast.forecasted_conversions} forecasted conversions). Recorded converted deal value is **₹{forecast.converted_deal_value:,.0f}**."
            )
        answer_text = "\n\n".join(parts)

    return AIInsightsResponse(
        question=question,
        answer=answer_text,
        metrics_used=metrics_context,
        date_range=overview.date_range,
        data_vs_estimates_note=(
            "Lead counts, status transitions, follow-up completions, and recorded deal_value are measured database figures. "
            "Conversion probabilities, weighted pipeline, and future sales forecasts are explicitly labeled estimates."
        ),
        recommended_actions=recommended_actions,
        generated_by=generated_by,
    )
