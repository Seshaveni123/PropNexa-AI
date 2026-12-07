from datetime import date, datetime, timedelta, timezone
import json
import math
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.entities import (
    Appointment,
    CallSummary,
    ConversationMessage,
    ConversationSession,
    FollowUp,
)
from app.models.lead import Lead, LeadActivity, LeadScoreHistory
from app.models.property import Property
from app.schemas.intelligence import (
    ConversionPrediction,
    EngagementIndicators,
    FollowUpPerformanceSummary,
    LeadIntelligenceListResponse,
    LeadIntelligenceResponse,
    LeadScoreHistoryItem,
    MLEvaluationMetrics,
    PropertyInterestSummary,
    ScoringFactor,
)
from app.services.matching_service import calculate_buyer_property_match

MIN_ML_SAMPLES = 30
MIN_ML_CLASS_COUNT = 8
ACTIVE_APPT_STATUSES = {"scheduled", "confirmed", "Confirmed", "rescheduled"}
COMPLETED_APPT_STATUSES = {"completed", "Completed"}


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _safe_json_list(raw: Optional[str]) -> List[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _classify_score(score: int) -> str:
    if score >= 70:
        return "HOT"
    if score >= 40:
        return "WARM"
    return "COLD"


def _evaluate_or_train_ml_model(
    db: Session, agency_id: int
) -> Tuple[Optional[Pipeline], MLEvaluationMetrics]:
    """
    Evaluate and train a leak-free conversion probability classifier if sufficient
    labeled historical leads ('converted' vs 'lost') exist in the agency.

    Uses strictly pre-outcome signals (budget, preferences, source, purpose,
    conversation volume, follow-up completions, site visits) — never post-outcome status.
    """
    labeled_leads = (
        db.query(Lead)
        .filter(
            Lead.agency_id == agency_id,
            Lead.lead_status.in_(["converted", "lost"]),
        )
        .all()
    )

    total_labeled = len(labeled_leads)
    positives = sum(1 for l in labeled_leads if l.lead_status == "converted")
    negatives = total_labeled - positives

    if total_labeled < MIN_ML_SAMPLES or positives < MIN_ML_CLASS_COUNT or negatives < MIN_ML_CLASS_COUNT:
        return None, MLEvaluationMetrics(
            trained=False,
            model_name=None,
            sample_count=total_labeled,
            positive_count=positives,
            negative_count=negatives,
            train_size=0,
            test_size=0,
            status_note=(
                f"Insufficient historical labeled outcomes for validated ML training "
                f"(found {total_labeled} closed leads: {positives} converted, {negatives} lost; "
                f"requires >= {MIN_ML_SAMPLES} total and >= {MIN_ML_CLASS_COUNT} per class). "
                "Using transparent rule-based estimate."
            ),
        )

    lead_ids = [l.id for l in labeled_leads]
    # Batch pre-outcome activity signals
    fu_rows = (
        db.query(FollowUp.lead_id, FollowUp.status, func.count(FollowUp.id))
        .filter(FollowUp.agency_id == agency_id, FollowUp.lead_id.in_(lead_ids))
        .group_by(FollowUp.lead_id, FollowUp.status)
        .all()
    )
    fu_map: Dict[int, Dict[str, int]] = {}
    for lid, st, cnt in fu_rows:
        fu_map.setdefault(lid, {})[st] = cnt

    appt_rows = (
        db.query(Appointment.lead_id, Appointment.status, func.count(Appointment.id))
        .filter(Appointment.agency_id == agency_id, Appointment.lead_id.in_(lead_ids))
        .group_by(Appointment.lead_id, Appointment.status)
        .all()
    )
    appt_map: Dict[int, Dict[str, int]] = {}
    for lid, st, cnt in appt_rows:
        appt_map.setdefault(lid, {})[(st or "").lower()] = cnt

    sess_rows = (
        db.query(ConversationSession.lead_id, func.count(ConversationSession.session_id))
        .filter(ConversationSession.lead_id.in_(lead_ids))
        .group_by(ConversationSession.lead_id)
        .all()
    )
    sess_map = {lid: cnt for lid, cnt in sess_rows if lid is not None}

    X_rows: List[List[float]] = []
    y_rows: List[int] = []
    for l in labeled_leads:
        X_rows.append(_extract_ml_feature_vector(l, fu_map.get(l.id, {}), appt_map.get(l.id, {}), sess_map.get(l.id, 0)))
        y_rows.append(1 if l.lead_status == "converted" else 0)

    X = np.array(X_rows, dtype=float)
    y = np.array(y_rows, dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=500, random_state=42)),
    ])
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    y_prob = pipeline.predict_proba(X_test)[:, 1]

    prec = round(float(precision_score(y_test, y_pred, zero_division=0)), 3)
    rec = round(float(recall_score(y_test, y_pred, zero_division=0)), 3)
    f1 = round(float(f1_score(y_test, y_pred, zero_division=0)), 3)
    roc_auc = round(float(roc_auc_score(y_test, y_prob)), 3) if len(set(y_test)) > 1 else None
    pr_auc = round(float(average_precision_score(y_test, y_prob)), 3) if len(set(y_test)) > 1 else None

    metrics = MLEvaluationMetrics(
        trained=True,
        model_name="LogisticRegression (Balanced, Stratified 75/25 Split)",
        sample_count=total_labeled,
        positive_count=positives,
        negative_count=negatives,
        train_size=len(X_train),
        test_size=len(X_test),
        precision=prec,
        recall=rec,
        f1_score=f1,
        roc_auc=roc_auc,
        pr_auc=pr_auc,
        status_note=(
            f"Trained on {len(X_train)} closed agency leads and evaluated on {len(X_test)} held-out leads "
            f"(ROC-AUC: {roc_auc}, PR-AUC: {pr_auc}, F1: {f1})."
        ),
    )
    return pipeline, metrics


def _extract_ml_feature_vector(
    lead: Lead,
    fu_counts: Dict[str, int],
    appt_counts: Dict[str, int],
    session_count: int,
) -> List[float]:
    """Leak-free numeric feature vector using only pre-outcome CRM attributes & engagement."""
    has_budget = 1.0 if (lead.budget_min or lead.budget_max or lead.budget) else 0.0
    budget_mid = float(((lead.budget_min or 0) + (lead.budget_max or lead.budget_min or 0)) / 2.0) / 10_000_000.0
    pref_completeness = sum([
        1.0 if lead.preferred_city else 0.0,
        1.0 if lead.preferred_locality else 0.0,
        1.0 if lead.preferred_property_type else 0.0,
        1.0 if lead.preferred_bhk else 0.0,
        1.0 if (lead.preferred_area_min or lead.preferred_area_max) else 0.0,
    ]) / 5.0
    has_contact = 1.0 if (lead.email and (lead.phone_number or lead.phone)) else 0.0
    is_referral_or_walkin = 1.0 if (lead.lead_source or "").lower() in ("referral", "walk_in") else 0.0
    completed_fu = float(fu_counts.get("completed", 0))
    missed_fu = float(fu_counts.get("missed", 0))
    completed_visits = float(appt_counts.get("completed", 0))
    scheduled_visits = float(sum(appt_counts.get(k, 0) for k in ("scheduled", "confirmed", "rescheduled")))
    temp_num = 1.0 if (lead.lead_temperature or "").lower() == "hot" else (0.5 if (lead.lead_temperature or "").lower() == "warm" else 0.0)
    return [
        has_budget,
        budget_mid,
        pref_completeness,
        has_contact,
        is_referral_or_walkin,
        completed_fu,
        missed_fu,
        completed_visits,
        scheduled_visits,
        float(session_count),
        temp_num,
    ]


def evaluate_lead_intelligence(
    db: Session,
    lead: Lead,
    available_properties: Optional[List[Property]] = None,
    ml_bundle: Optional[Tuple[Optional[Pipeline], MLEvaluationMetrics]] = None,
    lead_followups: Optional[List[FollowUp]] = None,
    lead_appointments: Optional[List[Appointment]] = None,
    lead_sessions: Optional[List[ConversationSession]] = None,
    lead_activities: Optional[List[LeadActivity]] = None,
    lead_summaries: Optional[List[CallSummary]] = None,
    user_msg_count: Optional[int] = None,
) -> LeadIntelligenceResponse:
    """Compute transparent 0-100 AI score, factor breakdown, missing info, and conversion estimate."""
    now = datetime.now(timezone.utc)
    today_str = date.today().isoformat()
    agency_id = lead.agency_id or 1

    # Load related data only if not pre-batched
    if available_properties is None:
        available_properties = (
            db.query(Property)
            .filter(Property.agency_id == agency_id, Property.property_status == "Available")
            .all()
        )
    if lead_followups is None:
        lead_followups = (
            db.query(FollowUp)
            .filter(FollowUp.agency_id == agency_id, FollowUp.lead_id == lead.id)
            .all()
        )
    if lead_appointments is None:
        lead_appointments = (
            db.query(Appointment)
            .filter(Appointment.agency_id == agency_id, Appointment.lead_id == lead.id)
            .all()
        )
    if lead_sessions is None:
        lead_sessions = (
            db.query(ConversationSession)
            .filter(ConversationSession.lead_id == lead.id)
            .all()
        )
    if lead_activities is None:
        lead_activities = (
            db.query(LeadActivity)
            .filter(LeadActivity.agency_id == agency_id, LeadActivity.lead_id == lead.id)
            .order_by(LeadActivity.created_at.desc())
            .all()
        )
    if lead_summaries is None:
        lead_summaries = (
            db.query(CallSummary)
            .filter(CallSummary.lead_id == lead.id)
            .order_by(CallSummary.created_at.desc())
            .all()
        )
    if user_msg_count is None:
        sess_ids = [s.session_id for s in lead_sessions]
        user_msg_count = (
            db.query(func.count(ConversationMessage.id))
            .filter(
                ConversationMessage.session_id.in_(sess_ids),
                ConversationMessage.role == "user",
            )
            .scalar() or 0
            if sess_ids
            else 0
        )

    positive_factors: List[ScoringFactor] = []
    negative_factors: List[ScoringFactor] = []
    missing_info: List[str] = []
    raw_score = 0

    # --- 1. Property Matches & Budget Compatibility (up to 25 pts) ---
    matched_scores = []
    for prop in available_properties:
        m = calculate_buyer_property_match(lead, prop)
        if m.match_score >= 45:
            matched_scores.append(m)
    matched_scores.sort(key=lambda x: x.match_score, reverse=True)

    has_numeric_budget = lead.budget_min is not None or lead.budget_max is not None
    has_text_budget = bool((lead.budget or "").strip())

    if has_numeric_budget and matched_scores:
        best_match = matched_scores[0]
        if best_match.budget_score >= 25:
            raw_score += 25
            positive_factors.append(
                ScoringFactor(
                    factor="Budget & Inventory Fit",
                    points=25,
                    impact="positive",
                    detail=f"Budget aligns closely with {len(matched_scores)} available listing(s), led by '{best_match.property.property_title}' ({best_match.match_score}% match).",
                )
            )
        else:
            raw_score += 18
            positive_factors.append(
                ScoringFactor(
                    factor="Budget Captured & Partial Fit",
                    points=18,
                    impact="positive",
                    detail=f"Budget stated with {len(matched_scores)} partial inventory match(es).",
                )
            )
    elif has_numeric_budget or has_text_budget:
        raw_score += 13
        positive_factors.append(
            ScoringFactor(
                factor="Budget Stated",
                points=13,
                impact="positive",
                detail="Buyer budget captured, though exact matching inventory is currently limited.",
            )
        )
    else:
        missing_info.append("Budget range (min/max) not specified")
        negative_factors.append(
            ScoringFactor(
                factor="Missing Budget Signal",
                points=-5,
                impact="negative",
                detail="No quantified budget recorded to validate affordability against agency inventory.",
            )
        )
        raw_score -= 5

    # --- 2. Property & Location Preferences Clarity (up to 15 pts) ---
    pref_pts = 0
    if lead.preferred_city:
        pref_pts += 4
    else:
        missing_info.append("Preferred city missing")
    if lead.preferred_locality:
        pref_pts += 4
    else:
        missing_info.append("Preferred locality/neighbourhood missing")
    if lead.preferred_property_type:
        pref_pts += 3
    else:
        missing_info.append("Property type preference (Apartment/Villa/Plot) missing")
    if lead.preferred_bhk:
        pref_pts += 2
    else:
        missing_info.append("BHK configuration missing")
    if lead.preferred_area_min or lead.preferred_area_max:
        pref_pts += 2

    if pref_pts >= 10:
        raw_score += pref_pts
        positive_factors.append(
            ScoringFactor(
                factor="Clear Property Requirements",
                points=pref_pts,
                impact="positive",
                detail=f"Specific criteria captured ({lead.preferred_bhk or 'property'} in {lead.preferred_locality or lead.preferred_city}).",
            )
        )
    elif pref_pts > 0:
        raw_score += pref_pts
        positive_factors.append(
            ScoringFactor(
                factor="Partial Property Criteria",
                points=pref_pts,
                impact="positive",
                detail="Partial location or configuration preferences recorded.",
            )
        )

    # Contact completeness check
    if not lead.email:
        missing_info.append("Buyer email address missing")
    if not (lead.phone_number or lead.phone):
        missing_info.append("Primary phone number missing")
    if not lead.timeline:
        missing_info.append("Target purchase timeline not captured")

    # --- 3. Buyer Engagement, Conversations & Contact Recency (up to 20 pts, or recency penalty) ---
    conv_count = len(lead_sessions)
    act_count = len(lead_activities)
    eng_pts = 0

    if conv_count > 0 or user_msg_count >= 2:
        conv_pts = min(10, conv_count * 4 + min(6, user_msg_count))
        eng_pts += conv_pts
        positive_factors.append(
            ScoringFactor(
                factor="Active Buyer Conversations",
                points=conv_pts,
                impact="positive",
                detail=f"{conv_count} AI/agent session(s) with {user_msg_count} buyer turn(s).",
            )
        )
    elif act_count >= 3:
        eng_pts += 4
        positive_factors.append(
            ScoringFactor(
                factor="CRM Touchpoint Momentum",
                points=4,
                impact="positive",
                detail=f"{act_count} recorded CRM activities tracking active engagement.",
            )
        )

    sentiment = lead.sentiment or (lead_summaries[0].sentiment if lead_summaries else None)
    if sentiment == "Positive":
        eng_pts += 6
        positive_factors.append(
            ScoringFactor(
                factor="Positive Buyer Sentiment",
                points=6,
                impact="positive",
                detail="Analyzed buyer conversation indicates positive buying interest.",
            )
        )
    elif sentiment == "Negative":
        eng_pts -= 6
        negative_factors.append(
            ScoringFactor(
                factor="Negative / Hesitant Sentiment",
                points=-6,
                impact="negative",
                detail="Buyer expressed objections or negative sentiment in conversation.",
            )
        )

    # Recency of last meaningful contact/activity
    timestamps = [_ensure_aware(lead.updated_at), _ensure_aware(lead.created_at)]
    for a in lead_activities:
        if a.created_at:
            timestamps.append(_ensure_aware(a.created_at))
    for s in lead_sessions:
        if s.last_message_at:
            timestamps.append(_ensure_aware(s.last_message_at))
    valid_ts = [t for t in timestamps if t is not None]
    last_contact_dt = max(valid_ts) if valid_ts else now
    days_since_contact = max(0, (now - last_contact_dt).days)

    status_lower = (lead.lead_status or "new").lower()
    if status_lower not in ("converted", "lost"):
        if days_since_contact <= 3:
            eng_pts += 4
            positive_factors.append(
                ScoringFactor(
                    factor="Recent Engagement",
                    points=4,
                    impact="positive",
                    detail=f"Last interaction occurred {days_since_contact} day(s) ago.",
                )
            )
        elif days_since_contact > 14:
            eng_pts -= 10
            negative_factors.append(
                ScoringFactor(
                    factor="Stale Lead / Inactivity",
                    points=-10,
                    impact="negative",
                    detail=f"No recorded activity or touchpoint in {days_since_contact} days.",
                )
            )
        elif days_since_contact > 7:
            eng_pts -= 5
            negative_factors.append(
                ScoringFactor(
                    factor="Cooling Activity",
                    points=-5,
                    impact="negative",
                    detail=f"Last activity was {days_since_contact} days ago (>7 days).",
                )
            )

    raw_score += eng_pts

    # --- 4. Follow-up Completion History (up to 15 pts) ---
    completed_fu = [f for f in lead_followups if f.status == "completed"]
    pending_fu = [f for f in lead_followups if f.status == "pending"]
    overdue_fu = [
        f for f in lead_followups
        if f.status == "missed" or (f.status == "pending" and f.scheduled_date < today_str)
    ]

    if completed_fu:
        fu_pts = min(10, len(completed_fu) * 5)
        raw_score += fu_pts
        positive_factors.append(
            ScoringFactor(
                factor="Follow-up Execution",
                points=fu_pts,
                impact="positive",
                detail=f"{len(completed_fu)} follow-up task(s) completed with buyer.",
            )
        )
    if pending_fu and not overdue_fu:
        raw_score += 5
        positive_factors.append(
            ScoringFactor(
                factor="Scheduled Next Follow-up",
                points=5,
                impact="positive",
                detail=f"{len(pending_fu)} upcoming follow-up scheduled cleanly.",
            )
        )
    if overdue_fu and status_lower not in ("converted", "lost"):
        pen = min(10, len(overdue_fu) * 5)
        raw_score -= pen
        negative_factors.append(
            ScoringFactor(
                factor="Overdue Follow-ups",
                points=-pen,
                impact="negative",
                detail=f"{len(overdue_fu)} overdue or missed follow-up task(s) risking lead drop-off.",
            )
        )

    # --- 5. Site Visit & Property Interest Activity (up to 15 pts) ---
    scheduled_visits = [a for a in lead_appointments if a.status in ACTIVE_APPT_STATUSES]
    completed_visits = [a for a in lead_appointments if a.status in COMPLETED_APPT_STATUSES]
    cancelled_visits = [a for a in lead_appointments if (a.status or "").lower() in ("cancelled", "no_show")]

    if completed_visits or status_lower in ("site_visit", "negotiation", "converted"):
        raw_score += 15
        positive_factors.append(
            ScoringFactor(
                factor="Site Visit / High-Intent Stage",
                points=15,
                impact="positive",
                detail=f"Buyer progressed to property inspection/negotiation ({len(completed_visits)} completed visit(s)).",
            )
        )
    elif scheduled_visits:
        raw_score += 12
        positive_factors.append(
            ScoringFactor(
                factor="Site Visit Booked",
                points=12,
                impact="positive",
                detail=f"{len(scheduled_visits)} upcoming property site visit scheduled.",
            )
        )
    elif cancelled_visits:
        raw_score -= 4
        negative_factors.append(
            ScoringFactor(
                factor="Cancelled / Missed Visit",
                points=-4,
                impact="negative",
                detail=f"{len(cancelled_visits)} site visit(s) cancelled or marked no-show.",
            )
        )

    # --- 6. Purchase Timeline, Status & Temperature (up to 15 pts) ---
    stage_bonus_map = {
        "new": 2,
        "contacted": 4,
        "qualified": 8,
        "site_visit": 11,
        "negotiation": 13,
        "converted": 15,
        "lost": -25,
    }
    st_pts = stage_bonus_map.get(status_lower, 2)
    raw_score += st_pts
    if st_pts > 5:
        positive_factors.append(
            ScoringFactor(
                factor="Pipeline Stage Progression",
                points=st_pts,
                impact="positive",
                detail=f"Lead reached '{status_lower.replace('_', ' ')}' stage.",
            )
        )
    elif st_pts < 0:
        negative_factors.append(
            ScoringFactor(
                factor="Closed-Lost Status",
                points=st_pts,
                impact="negative",
                detail="Lead is currently marked as Lost.",
            )
        )

    timeline_txt = (lead.timeline or "").lower()
    if any(kw in timeline_txt for kw in ("immediate", "30 day", "this month", "asap", "1 month")):
        raw_score += 5
        positive_factors.append(
            ScoringFactor(
                factor="Urgent Purchase Timeline",
                points=5,
                impact="positive",
                detail=f"Stated near-term timeline: '{lead.timeline}'.",
            )
        )
    elif (lead.lead_temperature or "").lower() == "hot":
        raw_score += 5
        positive_factors.append(
            ScoringFactor(
                factor="Hot Buyer Temperature",
                points=5,
                impact="positive",
                detail="Lead marked HOT based on buying signals.",
            )
        )
    elif (lead.lead_temperature or "").lower() == "cold":
        raw_score -= 5
        negative_factors.append(
            ScoringFactor(
                factor="Cold Temperature",
                points=-5,
                impact="negative",
                detail="Lead temperature classified as COLD.",
            )
        )

    # Bound final score cleanly
    if status_lower == "converted":
        final_score = max(85, min(100, raw_score))
    elif status_lower == "lost":
        final_score = max(0, min(25, raw_score))
    else:
        final_score = max(0, min(100, raw_score))

    category = _classify_score(final_score)

    # Properties discussed across summaries
    discussed: List[str] = []
    for summ in lead_summaries:
        for p in _safe_json_list(summ.properties_discussed_json):
            if p and str(p) not in discussed:
                discussed.append(str(p))

    # Build Recommended Next Action
    if status_lower == "converted":
        next_action = "Complete post-sale documentation and onboarding handoff."
    elif status_lower == "lost":
        next_action = "Archive or schedule a low-frequency 60-day re-engagement check."
    elif overdue_fu:
        next_action = f"Complete {len(overdue_fu)} overdue follow-up task(s) immediately."
    elif not scheduled_visits and final_score >= 65 and matched_scores:
        next_action = f"Invite buyer for a site visit at '{matched_scores[0].property.property_title}'."
    elif missing_info:
        next_action = f"Conduct discovery call/WhatsApp to capture: {missing_info[0]}."
    elif scheduled_visits:
        next_action = f"Confirm upcoming site visit on {scheduled_visits[0].scheduled_date} at {scheduled_visits[0].scheduled_time}."
    else:
        next_action = "Share curated matching listings and schedule next touchpoint."

    # Build Explanation Summary
    top_pos = ", ".join(f.factor for f in positive_factors[:3]) if positive_factors else "baseline inquiry"
    top_neg = f" Constraints: {', '.join(f.factor for f in negative_factors[:2])}." if negative_factors else ""
    explanation = (
        f"Score {final_score}/100 ({category}) driven by {top_pos}.{top_neg}"
    )

    # --- Conversion Probability Prediction ---
    if ml_bundle is None:
        ml_bundle = _evaluate_or_train_ml_model(db, agency_id)
    pipeline, ml_metrics = ml_bundle

    influencing = [f"{f.factor} (+{f.points} pts)" for f in positive_factors[:3]] + [
        f"{f.factor} ({f.points} pts)" for f in negative_factors[:2]
    ]

    if status_lower == "converted":
        prob = 1.0
        method = "measured_outcome"
        is_estimate = False
        pred_label = "Confirmed Outcome (Converted)"
    elif status_lower == "lost":
        prob = 0.0
        method = "measured_outcome"
        is_estimate = False
        pred_label = "Confirmed Outcome (Lost)"
    elif pipeline is not None and ml_metrics.trained:
        fu_counts = {"completed": len(completed_fu), "missed": len(overdue_fu)}
        appt_counts = {
            "completed": len(completed_visits),
            "scheduled": len(scheduled_visits),
        }
        feat = np.array([_extract_ml_feature_vector(lead, fu_counts, appt_counts, conv_count)], dtype=float)
        prob = round(float(pipeline.predict_proba(feat)[0][1]), 3)
        method = "ml_logistic_regression"
        is_estimate = True
        pred_label = "Trained ML Model Prediction (Logistic Regression)"
    else:
        # Transparent calibrated rule-based estimate
        stage_prob_base = {
            "new": 0.12,
            "contacted": 0.20,
            "qualified": 0.35,
            "site_visit": 0.52,
            "negotiation": 0.72,
        }.get(status_lower, 0.15)
        score_component = (final_score / 100.0) * 0.45
        visit_bonus = 0.10 if (scheduled_visits or completed_visits) else 0.0
        inactivity_pen = 0.12 if days_since_contact > 14 else (0.05 if days_since_contact > 7 else 0.0)
        overdue_pen = 0.08 if overdue_fu else 0.0
        prob = round(max(0.05, min(0.92, stage_prob_base * 0.55 + score_component + visit_bonus - inactivity_pen - overdue_pen)), 3)
        method = "rule_based_estimate"
        is_estimate = True
        pred_label = "Rule-Based Estimate (Transparent CRM Heuristic)"

    # Segments assignment for Lead Intelligence filtering
    segments: List[str] = []
    if status_lower not in ("converted", "lost"):
        if final_score >= 70 or (lead.lead_temperature or "").lower() == "hot":
            segments.append("high_priority")
        if days_since_contact > 7 or sentiment == "Negative" or len(negative_factors) >= 2:
            segments.append("declining_engagement")
        if overdue_fu or (not pending_fu and final_score >= 40):
            segments.append("needs_followup")
        if scheduled_visits:
            segments.append("upcoming_visits")
        if days_since_contact >= 10:
            segments.append("inactive")

    total_fu = len(lead_followups)
    comp_rate = round((len(completed_fu) / total_fu) * 100.0, 1) if total_fu > 0 else 0.0
    next_fu_sorted = sorted(pending_fu, key=lambda x: (x.scheduled_date, x.scheduled_time))
    next_fu_str = (
        f"{next_fu_sorted[0].title} ({next_fu_sorted[0].scheduled_date} {next_fu_sorted[0].scheduled_time})"
        if next_fu_sorted
        else None
    )

    return LeadIntelligenceResponse(
        lead_id=lead.id,
        agency_id=agency_id,
        lead_name=lead.full_name or lead.name or f"Lead #{lead.id}",
        lead_status=lead.lead_status,
        lead_temperature=lead.lead_temperature,
        assigned_rep_id=lead.assigned_rep_id,
        assigned_rep_name=lead.assigned_rep.name if lead.assigned_rep else None,
        preferred_city=lead.preferred_city,
        preferred_locality=lead.preferred_locality,
        preferred_bhk=lead.preferred_bhk,
        budget=lead.budget,
        deal_value=lead.deal_value,
        score=final_score,
        category=category,
        explanation=explanation,
        positive_factors=positive_factors,
        negative_factors=negative_factors,
        missing_info=missing_info,
        engagement_indicators=EngagementIndicators(
            conversation_count=conv_count,
            user_messages=int(user_msg_count),
            total_activities=act_count,
            last_contact_days_ago=days_since_contact,
            completed_followups=len(completed_fu),
            pending_followups=len(pending_fu),
            overdue_followups=len(overdue_fu),
            site_visits_scheduled=len(scheduled_visits),
            site_visits_completed=len(completed_visits),
            sentiment=sentiment,
            property_matches_count=len(matched_scores),
        ),
        property_interest_summary=PropertyInterestSummary(
            preferred_city=lead.preferred_city,
            preferred_locality=lead.preferred_locality,
            preferred_property_type=lead.preferred_property_type,
            preferred_bhk=lead.preferred_bhk,
            budget_display=lead.budget,
            matched_properties_count=len(matched_scores),
            top_matched_property_title=matched_scores[0].property.property_title if matched_scores else None,
            top_match_score=matched_scores[0].match_score if matched_scores else None,
            properties_discussed=discussed,
        ),
        followup_performance=FollowUpPerformanceSummary(
            total_followups=total_fu,
            completed_count=len(completed_fu),
            pending_count=len(pending_fu),
            overdue_count=len(overdue_fu),
            completion_rate_pct=comp_rate,
            next_scheduled_followup=next_fu_str,
        ),
        conversion_prediction=ConversionPrediction(
            probability=prob,
            percentage=int(round(prob * 100)),
            category=category,
            method=method,
            is_estimate=is_estimate,
            prediction_label=pred_label,
            influencing_factors=influencing,
            recommended_next_action=next_action,
            ml_evaluation=ml_metrics,
        ),
        recommended_next_action=next_action,
        segments=segments,
        calculated_at=now,
        is_demo=lead.is_demo,
    )


def recalculate_lead_intelligence(
    db: Session,
    agency_id: int,
    lead_id: int,
    trigger_event: str = "manual_recalculation",
    force_record: bool = True,
    commit: bool = True,
) -> LeadIntelligenceResponse:
    lead = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep))
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    prev_score = lead.lead_score
    intel = evaluate_lead_intelligence(db, lead)

    is_legacy_b2b = bool(
        lead.company
        and not any(
            [
                lead.preferred_city,
                lead.preferred_locality,
                lead.preferred_property_type,
                lead.preferred_bhk,
                lead.budget_min,
                lead.budget_max,
            ]
        )
    )

    if trigger_event == "manual_recalculation" or not is_legacy_b2b:
        lead.lead_score = intel.score
        lead.lead_category = intel.category
    lead.updated_at = datetime.now(timezone.utc)

    latest_hist = (
        db.query(LeadScoreHistory)
        .filter(LeadScoreHistory.lead_id == lead.id, LeadScoreHistory.agency_id == agency_id)
        .order_by(LeadScoreHistory.created_at.desc())
        .first()
    )

    if force_record or latest_hist is None or latest_hist.score != intel.score:
        hist = LeadScoreHistory(
            agency_id=agency_id,
            lead_id=lead.id,
            score=intel.score,
            previous_score=prev_score,
            category=intel.category,
            conversion_probability=intel.conversion_prediction.probability,
            prediction_method=intel.conversion_prediction.method,
            positive_factors_json=json.dumps([f.model_dump() for f in intel.positive_factors]),
            negative_factors_json=json.dumps([f.model_dump() for f in intel.negative_factors]),
            missing_info_json=json.dumps(intel.missing_info),
            explanation=intel.explanation,
            trigger_event=trigger_event,
        )
        db.add(hist)

    if commit:
        db.commit()
        db.refresh(lead)
    else:
        db.flush()

    return intel


def get_lead_intelligence(db: Session, agency_id: int, lead_id: int) -> LeadIntelligenceResponse:
    lead = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep))
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    # Ensure at least an initial score snapshot exists
    has_hist = (
        db.query(LeadScoreHistory.id)
        .filter(LeadScoreHistory.lead_id == lead_id, LeadScoreHistory.agency_id == agency_id)
        .first()
    )
    if not has_hist:
        return recalculate_lead_intelligence(
            db, agency_id=agency_id, lead_id=lead_id, trigger_event="initial_evaluation", force_record=True
        )
    return evaluate_lead_intelligence(db, lead)


def get_lead_score_history(
    db: Session, agency_id: int, lead_id: int
) -> List[LeadScoreHistoryItem]:
    lead = db.query(Lead.id).filter(Lead.id == lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    rows = (
        db.query(LeadScoreHistory)
        .filter(LeadScoreHistory.lead_id == lead_id, LeadScoreHistory.agency_id == agency_id)
        .order_by(LeadScoreHistory.created_at.desc(), LeadScoreHistory.id.desc())
        .all()
    )

    items: List[LeadScoreHistoryItem] = []
    for r in rows:
        delta = r.score - (r.previous_score if r.previous_score is not None else r.score)
        items.append(
            LeadScoreHistoryItem(
                id=r.id,
                lead_id=r.lead_id,
                score=r.score,
                previous_score=r.previous_score,
                score_delta=delta,
                category=r.category,
                conversion_probability=r.conversion_probability,
                prediction_method=r.prediction_method,
                positive_factors=_safe_json_list(r.positive_factors_json),
                negative_factors=_safe_json_list(r.negative_factors_json),
                missing_info=_safe_json_list(r.missing_info_json),
                explanation=r.explanation,
                trigger_event=r.trigger_event,
                created_at=_ensure_aware(r.created_at) or datetime.now(timezone.utc),
            )
        )
    return items


def list_leads_intelligence(
    db: Session,
    agency_id: int,
    segment: Optional[str] = None,
    temperature: Optional[str] = None,
    status_filter: Optional[str] = None,
    city: Optional[str] = None,
    assigned_rep_id: Optional[int] = None,
    sort_by: str = "score",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> LeadIntelligenceListResponse:
    """Batch-evaluate intelligence across agency leads without N+1 queries."""
    query = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep))
        .filter(Lead.agency_id == agency_id)
    )
    if temperature and temperature.lower() != "all":
        query = query.filter(Lead.lead_temperature == temperature.lower())
    if status_filter and status_filter.lower() != "all":
        query = query.filter(Lead.lead_status == status_filter.lower())
    if city and city.lower() != "all":
        query = query.filter(Lead.preferred_city.ilike(city))
    if assigned_rep_id is not None:
        query = query.filter(Lead.assigned_rep_id == assigned_rep_id)

    leads = query.all()
    if not leads:
        return LeadIntelligenceListResponse(
            items=[],
            total=0,
            page=page,
            page_size=page_size,
            total_pages=1,
            segment_counts={
                "all": 0,
                "high_priority": 0,
                "declining_engagement": 0,
                "needs_followup": 0,
                "upcoming_visits": 0,
                "inactive": 0,
            },
        )

    lead_ids = [l.id for l in leads]

    available_properties = (
        db.query(Property)
        .filter(Property.agency_id == agency_id, Property.property_status == "Available")
        .all()
    )
    ml_bundle = _evaluate_or_train_ml_model(db, agency_id)

    all_fus = db.query(FollowUp).filter(FollowUp.agency_id == agency_id, FollowUp.lead_id.in_(lead_ids)).all()
    fu_by_lead: Dict[int, List[FollowUp]] = {}
    for f in all_fus:
        fu_by_lead.setdefault(f.lead_id, []).append(f)

    all_appts = db.query(Appointment).filter(Appointment.agency_id == agency_id, Appointment.lead_id.in_(lead_ids)).all()
    appt_by_lead: Dict[int, List[Appointment]] = {}
    for a in all_appts:
        appt_by_lead.setdefault(a.lead_id, []).append(a)

    all_sess = db.query(ConversationSession).filter(ConversationSession.lead_id.in_(lead_ids)).all()
    sess_by_lead: Dict[int, List[ConversationSession]] = {}
    sess_to_lead: Dict[str, int] = {}
    for s in all_sess:
        if s.lead_id:
            sess_by_lead.setdefault(s.lead_id, []).append(s)
            sess_to_lead[s.session_id] = s.lead_id

    msg_by_lead: Dict[int, int] = {}
    if sess_to_lead:
        msg_rows = (
            db.query(ConversationMessage.session_id, func.count(ConversationMessage.id))
            .filter(
                ConversationMessage.session_id.in_(list(sess_to_lead.keys())),
                ConversationMessage.role == "user",
            )
            .group_by(ConversationMessage.session_id)
            .all()
        )
        for sid, cnt in msg_rows:
            lid = sess_to_lead.get(sid)
            if lid:
                msg_by_lead[lid] = msg_by_lead.get(lid, 0) + cnt

    all_acts = (
        db.query(LeadActivity)
        .filter(LeadActivity.agency_id == agency_id, LeadActivity.lead_id.in_(lead_ids))
        .all()
    )
    act_by_lead: Dict[int, List[LeadActivity]] = {}
    for act in all_acts:
        act_by_lead.setdefault(act.lead_id, []).append(act)

    all_summs = db.query(CallSummary).filter(CallSummary.lead_id.in_(lead_ids)).all()
    summ_by_lead: Dict[int, List[CallSummary]] = {}
    for sm in all_summs:
        if sm.lead_id:
            summ_by_lead.setdefault(sm.lead_id, []).append(sm)

    evaluated: List[LeadIntelligenceResponse] = []
    for l in leads:
        evaluated.append(
            evaluate_lead_intelligence(
                db=db,
                lead=l,
                available_properties=available_properties,
                ml_bundle=ml_bundle,
                lead_followups=fu_by_lead.get(l.id, []),
                lead_appointments=appt_by_lead.get(l.id, []),
                lead_sessions=sess_by_lead.get(l.id, []),
                lead_activities=act_by_lead.get(l.id, []),
                lead_summaries=summ_by_lead.get(l.id, []),
                user_msg_count=msg_by_lead.get(l.id, 0),
            )
        )

    segment_counts = {
        "all": len(evaluated),
        "high_priority": sum(1 for item in evaluated if "high_priority" in item.segments),
        "declining_engagement": sum(1 for item in evaluated if "declining_engagement" in item.segments),
        "needs_followup": sum(1 for item in evaluated if "needs_followup" in item.segments),
        "upcoming_visits": sum(1 for item in evaluated if "upcoming_visits" in item.segments),
        "inactive": sum(1 for item in evaluated if "inactive" in item.segments),
    }

    if segment and segment.lower() != "all":
        seg = segment.lower()
        evaluated = [item for item in evaluated if seg in item.segments]

    reverse = sort_order.lower() != "asc"
    if sort_by == "conversion_probability":
        evaluated.sort(key=lambda x: x.conversion_prediction.probability, reverse=reverse)
    elif sort_by == "inactivity":
        evaluated.sort(
            key=lambda x: x.engagement_indicators.last_contact_days_ago or 0,
            reverse=reverse,
        )
    else:
        evaluated.sort(key=lambda x: x.score, reverse=reverse)

    total = len(evaluated)
    total_pages = max(1, math.ceil(total / page_size))
    start_idx = (page - 1) * page_size
    paged = evaluated[start_idx : start_idx + page_size]

    return LeadIntelligenceListResponse(
        items=paged,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        segment_counts=segment_counts,
    )
