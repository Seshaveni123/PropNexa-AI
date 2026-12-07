from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.lead import Lead
from app.models.property import Property
from app.schemas.property import (
    LeadPropertyMatchesResponse,
    PropertyListResponse,
    PropertyMatchScore,
    PropertyResponse,
    SimilarPropertiesResponse,
)
from app.services.property_service import _to_property_response

MATCHING_DISCLAIMER = (
    "Match score is an automated algorithmic affinity estimate based on captured "
    "preferences and does not guarantee suitability or property availability."
)


def _format_inr(amount: Optional[float]) -> str:
    if amount is None or math.isnan(amount):
        return "₹0"
    if amount >= 10_000_000:
        cr = amount / 10_000_000
        return f"₹{cr:.2f} Cr" if cr % 1 != 0 else f"₹{int(cr)} Cr"
    if amount >= 100_000:
        lakh = amount / 100_000
        return f"₹{lakh:.1f} L" if lakh % 1 != 0 else f"₹{int(lakh)} L"
    return f"₹{amount:,.0f}"


def calculate_buyer_property_match(
    lead: Lead,
    prop: Property,
    weights: Optional[Dict[str, int]] = None,
) -> PropertyMatchScore:
    """Calculate an explainable 0–100 compatibility score between buyer preferences and an available property."""
    w = weights or {
        "budget": 30,
        "location": 25,
        "property_type": 15,
        "bhk": 15,
        "area": 10,
        "other": 5,
    }

    matching_criteria: List[str] = []
    unmatched_criteria: List[str] = []
    missing_preferences: List[str] = []

    # 1. Budget Compatibility (max 30 pts)
    budget_score = 0
    price = float(prop.price)
    b_min = lead.budget_min
    b_max = lead.budget_max

    if b_min is not None and b_max is not None:
        if b_min <= price <= b_max:
            budget_score = w["budget"]
            matching_criteria.append(
                f"Listed price {_format_inr(price)} fits comfortably within target budget ({_format_inr(b_min)} - {_format_inr(b_max)})."
            )
        elif (b_min * 0.90) <= price <= (b_max * 1.10):
            budget_score = int(w["budget"] * 0.67)  # 20 pts
            matching_criteria.append(
                f"Listed price {_format_inr(price)} is within 10% flexible range of target budget ({_format_inr(b_min)} - {_format_inr(b_max)})."
            )
        elif (b_min * 0.75) <= price <= (b_max * 1.25):
            budget_score = int(w["budget"] * 0.33)  # 10 pts
            unmatched_criteria.append(
                f"Price {_format_inr(price)} deviates up to 25% from preferred budget ({_format_inr(b_min)} - {_format_inr(b_max)})."
            )
        else:
            budget_score = 0
            unmatched_criteria.append(
                f"Price {_format_inr(price)} is outside buyer's stated budget ({_format_inr(b_min)} - {_format_inr(b_max)})."
            )
    elif b_max is not None:
        if price <= b_max:
            budget_score = w["budget"]
            matching_criteria.append(
                f"Listed price {_format_inr(price)} is within maximum budget ceiling ({_format_inr(b_max)})."
            )
        elif price <= b_max * 1.10:
            budget_score = int(w["budget"] * 0.60)  # 18 pts
            matching_criteria.append(
                f"Listed price {_format_inr(price)} slightly exceeds budget ceiling by <10%."
            )
        else:
            budget_score = 0
            unmatched_criteria.append(
                f"Price {_format_inr(price)} exceeds maximum budget ({_format_inr(b_max)})."
            )
    elif b_min is not None:
        if price >= b_min:
            budget_score = int(w["budget"] * 0.70)  # 21 pts
            matching_criteria.append(
                f"Listed price {_format_inr(price)} satisfies minimum entry budget ({_format_inr(b_min)})."
            )
        else:
            budget_score = int(w["budget"] * 0.20)
            unmatched_criteria.append(
                f"Listed price {_format_inr(price)} is below requested tier ({_format_inr(b_min)})."
            )
    else:
        budget_score = int(w["budget"] * 0.50)  # 15 pts neutral
        missing_preferences.append("Budget range not specified by buyer.")

    # 2. Location Compatibility (max 25 pts)
    location_score = 0
    pref_city = (lead.preferred_city or "").strip().lower()
    pref_loc = (lead.preferred_locality or "").strip().lower()
    prop_city = (prop.city or "").strip().lower()
    prop_loc = (prop.locality or "").strip().lower()

    if pref_city:
        if pref_city in prop_city or prop_city in pref_city:
            # City match (15 pts)
            location_score += 15
            matching_criteria.append(f"City match in {prop.city}.")

            # Check Locality (10 pts)
            if pref_loc:
                if (
                    pref_loc in prop_loc
                    or prop_loc in pref_loc
                    or any(part in prop_loc for part in pref_loc.split("/") if len(part.strip()) > 2)
                ):
                    location_score += 10
                    matching_criteria.append(f"Prime locality match in {prop.locality}.")
                else:
                    unmatched_criteria.append(
                        f"Located in {prop.locality}, while buyer requested {lead.preferred_locality}."
                    )
            else:
                location_score += 5  # Partial locality bonus if not specified
                missing_preferences.append("Locality preference not specified.")
        else:
            location_score = 0
            unmatched_criteria.append(
                f"City mismatch: property is in {prop.city}, buyer requested {lead.preferred_city}."
            )
    else:
        location_score = 10  # Neutral
        missing_preferences.append("City / location preference not specified.")

    # 3. Property Type Compatibility (max 15 pts)
    prop_type_score = 0
    pref_type = (lead.preferred_property_type or "").strip().lower()
    actual_type = (prop.property_type or "").strip().lower()

    if pref_type:
        if pref_type in actual_type or actual_type in pref_type:
            prop_type_score = w["property_type"]
            matching_criteria.append(f"Property type match: {prop.property_type}.")
        else:
            prop_type_score = 0
            unmatched_criteria.append(
                f"Property type mismatch: listing is a {prop.property_type}, buyer requested {lead.preferred_property_type}."
            )
    else:
        prop_type_score = 10  # Neutral
        missing_preferences.append("Property type preference not specified.")

    # 4. BHK Compatibility (max 15 pts)
    bhk_score = 0
    pref_bhk = (lead.preferred_bhk or "").strip().lower()
    actual_bhk = (prop.bhk or "").strip().lower()

    if pref_bhk:
        if pref_bhk == actual_bhk or pref_bhk in actual_bhk:
            bhk_score = w["bhk"]
            matching_criteria.append(f"BHK configuration match: {prop.bhk}.")
        else:
            # Check adjacent residential bedroom counts
            def _extract_num(s: str) -> Optional[int]:
                for word in s.split():
                    if word.isdigit():
                        return int(word)
                return None

            p_n = _extract_num(pref_bhk)
            a_n = _extract_num(actual_bhk)
            if p_n and a_n and abs(p_n - a_n) == 1:
                bhk_score = 7  # Close configuration
                matching_criteria.append(
                    f"Adjacent configuration: {prop.bhk} (buyer sought {lead.preferred_bhk})."
                )
            else:
                bhk_score = 0
                unmatched_criteria.append(
                    f"Configuration mismatch: {prop.bhk or 'N/A'} vs requested {lead.preferred_bhk}."
                )
    else:
        bhk_score = 8  # Neutral
        missing_preferences.append("BHK / room count preference not specified.")

    # 5. Area Compatibility (max 10 pts)
    area_score = 0
    area_min = lead.preferred_area_min
    area_max = lead.preferred_area_max
    prop_area = prop.built_up_area or prop.carpet_area

    if (area_min is not None or area_max is not None) and prop_area:
        in_range = True
        if area_min is not None and prop_area < area_min:
            in_range = False
        if area_max is not None and prop_area > area_max:
            in_range = False

        if in_range:
            area_score = w["area"]
            matching_criteria.append(
                f"Area of {prop_area:,.0f} sq.ft fits preferred area range."
            )
        elif (
            (area_min is None or prop_area >= area_min * 0.85)
            and (area_max is None or prop_area <= area_max * 1.15)
        ):
            area_score = 6
            matching_criteria.append(
                f"Area of {prop_area:,.0f} sq.ft is within 15% of requested dimensions."
            )
        else:
            area_score = 0
            unmatched_criteria.append(
                f"Area {prop_area:,.0f} sq.ft does not align with requested sizing."
            )
    else:
        area_score = 5  # Neutral
        if area_min is None and area_max is None:
            missing_preferences.append("Floor area requirement not specified.")

    # 6. Other Preferences (max 5 pts)
    other_score = 3
    purpose = (lead.purpose or "").strip().lower()
    if purpose == "invest":
        if prop.property_type in ["Commercial Property", "Plot"] or prop.featured:
            other_score = 5
            matching_criteria.append("High capital appreciation / commercial investment asset.")
        else:
            other_score = 4
    elif purpose == "buy":
        if (prop.possession_status or "").lower() == "ready to move":
            other_score = 5
            matching_criteria.append("Ready to move in immediately for end-use.")
        else:
            other_score = 3

    raw_total = budget_score + location_score + prop_type_score + bhk_score + area_score + other_score
    total_score = max(0, min(100, raw_total))

    # Determine Tier
    if total_score >= 85:
        tier = "Exceptional Match"
    elif total_score >= 70:
        tier = "Strong Match"
    elif total_score >= 50:
        tier = "Moderate Match"
    else:
        tier = "Low Match"

    # Construct articulate summary explanation
    lead_name = lead.full_name or lead.name or f"Lead #{lead.id}"
    explanation = (
        f"'{prop.property_title}' in {prop.locality}, {prop.city} is a {tier} ({total_score}%) for {lead_name}. "
        f"Priced at {_format_inr(price)} ({prop.bhk or prop.property_type}), it meets "
        f"{len(matching_criteria)} core buyer criteria."
    )
    if unmatched_criteria:
        explanation += f" Consider: {unmatched_criteria[0]}"

    return PropertyMatchScore(
        property=_to_property_response(prop),
        match_score=total_score,
        compatibility_tier=tier,
        budget_score=budget_score,
        location_score=location_score,
        property_type_score=prop_type_score,
        bhk_score=bhk_score,
        area_score=area_score,
        other_score=other_score,
        matching_criteria=matching_criteria,
        unmatched_criteria=unmatched_criteria,
        missing_preferences=missing_preferences,
        explanation=explanation,
        disclaimer=MATCHING_DISCLAIMER,
    )


def find_property_matches_for_lead(
    db: Session,
    agency_id: int,
    lead_id: int,
    min_score: int = 0,
    limit: int = 12,
) -> LeadPropertyMatchesResponse:
    """Evaluate all available properties within the same agency against the buyer's criteria."""
    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    # Strictly enforce: never recommend unavailable, sold, or deleted properties
    available_props = (
        db.query(Property)
        .options(joinedload(Property.images))
        .filter(
            Property.agency_id == agency_id,
            Property.property_status == "Available",
        )
        .all()
    )

    scored_matches: List[PropertyMatchScore] = []
    for prop in available_props:
        match_score_obj = calculate_buyer_property_match(lead, prop)
        if match_score_obj.match_score >= min_score:
            scored_matches.append(match_score_obj)

    # Sort descending by match score, then ascending by price
    scored_matches.sort(
        key=lambda m: (m.match_score, -float(m.property.price)),
        reverse=True,
    )

    preferences_summary = {
        "budget_min": lead.budget_min,
        "budget_max": lead.budget_max,
        "preferred_city": lead.preferred_city,
        "preferred_locality": lead.preferred_locality,
        "preferred_property_type": lead.preferred_property_type,
        "preferred_bhk": lead.preferred_bhk,
        "preferred_area_min": lead.preferred_area_min,
        "preferred_area_max": lead.preferred_area_max,
        "purpose": lead.purpose,
    }

    return LeadPropertyMatchesResponse(
        lead_id=lead.id,
        lead_name=lead.full_name or lead.name or f"Lead #{lead.id}",
        buyer_preferences=preferences_summary,
        total_evaluated=len(available_props),
        matched_count=len(scored_matches),
        matches=scored_matches[:limit],
        generated_at=datetime.now(timezone.utc),
    )


def find_similar_properties(
    db: Session,
    agency_id: int,
    property_id: int,
    limit: int = 4,
    only_public: bool = False,
) -> SimilarPropertiesResponse:
    """Find similar available properties within the same agency based on city, BHK, type, and price band."""
    target_q = db.query(Property).filter(
        Property.id == property_id, Property.agency_id == agency_id
    )
    if only_public:
        target_q = target_q.filter(
            Property.approval_status == "approved",
            Property.is_published == True,
        )
    target = target_q.first()
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Property #{property_id} not found in this agency.",
        )

    cand_q = (
        db.query(Property)
        .options(joinedload(Property.images))
        .filter(
            Property.agency_id == agency_id,
            Property.id != target.id,
            Property.property_status == "Available",
        )
    )
    if only_public:
        cand_q = cand_q.filter(
            Property.approval_status == "approved",
            Property.is_published == True,
        )
    candidates = cand_q.all()

    t_price = float(target.price)
    t_city = (target.city or "").lower()
    t_loc = (target.locality or "").lower()
    t_type = (target.property_type or "").lower()
    t_bhk = (target.bhk or "").lower()

    scored_candidates: List[Tuple[int, Property]] = []
    for p in candidates:
        sim_score = 0
        p_price = float(p.price)
        p_city = (p.city or "").lower()
        p_loc = (p.locality or "").lower()
        p_type = (p.property_type or "").lower()
        p_bhk = (p.bhk or "").lower()

        # Same city (+30)
        if t_city and p_city == t_city:
            sim_score += 30
            # Same locality (+20)
            if t_loc and p_loc == t_loc:
                sim_score += 20

        # Same property type (+25)
        if t_type and p_type == t_type:
            sim_score += 25

        # Same BHK (+15)
        if t_bhk and p_bhk == t_bhk:
            sim_score += 15

        # Price within +/- 30% (+15)
        if t_price > 0 and 0.70 * t_price <= p_price <= 1.30 * t_price:
            sim_score += 15

        scored_candidates.append((sim_score, p))

    scored_candidates.sort(key=lambda item: item[0], reverse=True)
    top_candidates = [item[1] for item in scored_candidates[:limit]]

    return SimilarPropertiesResponse(
        property_id=target.id,
        property_title=target.property_title,
        count=len(top_candidates),
        similar_properties=[_to_property_response(p) for p in top_candidates],
    )


def search_properties_advanced(
    db: Session,
    agency_id: int,
    query_str: Optional[str] = None,
    city: Optional[str] = None,
    locality: Optional[str] = None,
    project: Optional[str] = None,
    listing_purpose: Optional[str] = None,
    property_category: Optional[str] = None,
    property_type: Optional[str] = None,
    bhk: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    furnishing_status: Optional[str] = None,
    possession_status: Optional[str] = None,
    property_status: Optional[str] = None,
    amenities: Optional[str] = None,
    featured: Optional[bool] = None,
    is_demo: Optional[bool] = None,
    only_public: bool = False,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 12,
) -> PropertyListResponse:
    """Multi-parameter search and property discovery engine."""
    q = (
        db.query(Property)
        .options(joinedload(Property.images), joinedload(Property.media_assets))
        .filter(Property.agency_id == agency_id)
    )

    if only_public:
        q = q.filter(
            Property.approval_status == "approved",
            Property.is_published == True,
            Property.property_status != "Inactive",
        )

    if query_str and query_str.strip():
        term = f"%{query_str.strip()}%"
        q = q.filter(
            or_(
                Property.property_title.ilike(term),
                Property.project_name.ilike(term),
                Property.developer_name.ilike(term),
                Property.city.ilike(term),
                Property.locality.ilike(term),
                Property.description.ilike(term),
            )
        )

    if city and city.strip() and city.lower() != "all cities":
        q = q.filter(Property.city.ilike(f"%{city.strip()}%"))

    if locality and locality.strip():
        q = q.filter(Property.locality.ilike(f"%{locality.strip()}%"))

    if project and project.strip():
        q = q.filter(Property.project_name.ilike(f"%{project.strip()}%"))

    if listing_purpose and listing_purpose.strip() and listing_purpose.lower() != "all":
        q = q.filter(Property.listing_purpose == listing_purpose.strip().lower())

    if property_category and property_category.strip() and property_category.lower() != "all":
        cat = property_category.strip().lower()
        if cat == "commercial":
            q = q.filter(
                or_(
                    Property.property_category == "commercial",
                    Property.property_type.in_(["Commercial Property", "Office Space", "Shop"]),
                )
            )
        elif cat in ("plots_land", "plots"):
            q = q.filter(
                or_(
                    Property.property_category == "plots_land",
                    Property.property_type.in_(["Plot", "Residential Plot", "Agricultural Land"]),
                )
            )
        elif cat == "residential":
            q = q.filter(
                or_(
                    Property.property_category == "residential",
                    Property.property_type.in_(["Apartment", "Villa", "Independent House", "Penthouse"]),
                )
            )
        else:
            q = q.filter(Property.property_category == cat)

    if property_type and property_type.strip() and property_type.lower() != "all types":
        q = q.filter(Property.property_type == property_type.strip())

    if bhk and bhk.strip() and bhk.lower() != "all":
        q = q.filter(Property.bhk.ilike(f"%{bhk.strip()}%"))

    if min_price is not None:
        q = q.filter(Property.price >= min_price)

    if max_price is not None:
        q = q.filter(Property.price <= max_price)

    if min_area is not None:
        q = q.filter(
            or_(Property.built_up_area >= min_area, Property.carpet_area >= min_area)
        )

    if max_area is not None:
        q = q.filter(
            or_(Property.built_up_area <= max_area, Property.carpet_area <= max_area)
        )

    if furnishing_status and furnishing_status.strip() and furnishing_status.lower() != "all":
        q = q.filter(Property.furnishing_status == furnishing_status.strip())

    if possession_status and possession_status.strip() and possession_status.lower() != "all":
        q = q.filter(Property.possession_status == possession_status.strip())

    if property_status and property_status.strip() and property_status.lower() != "all":
        q = q.filter(Property.property_status == property_status.strip())

    if amenities and amenities.strip():
        for am in [a.strip() for a in amenities.split(",") if a.strip()]:
            q = q.filter(Property.amenities.ilike(f"%{am}%"))

    if featured is not None:
        q = q.filter(Property.featured == featured)

    if is_demo is not None:
        q = q.filter(Property.is_demo == is_demo)

    total = q.count()

    # Sorting
    if sort_by == "price":
        sort_col = Property.price
    elif sort_by in ["area", "built_up_area"]:
        sort_col = Property.built_up_area
    else:
        sort_col = Property.created_at

    if sort_order == "asc":
        q = q.order_by(sort_col.asc(), Property.id.asc())
    else:
        q = q.order_by(sort_col.desc(), Property.id.desc())

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size
    items = q.offset(offset).limit(page_size).all()

    return PropertyListResponse(
        items=[_to_property_response(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
