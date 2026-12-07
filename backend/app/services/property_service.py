import base64
import json
import math
import secrets
import urllib.parse
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT
from app.models.entities import Notification
from app.models.property import Property, PropertyImage, PropertyMedia
from app.schemas.property import (
    PropertyCreate,
    PropertyImageResponse,
    PropertyImageUploadRequest,
    PropertyListResponse,
    PropertyMediaResponse,
    PropertyMediaUploadRequest,
    PropertyResponse,
    PropertySummaryResponse,
    PropertyUpdate,
)

ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_MEDIA_MIME_TYPES = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_MEDIA_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB
PROPERTY_IMAGES_DIR = PROJECT_ROOT / "backend" / "data" / "property_images"
PROPERTY_MEDIA_DIR = PROJECT_ROOT / "backend" / "data" / "property_media"


def infer_property_category(
    property_type: str, explicit_category: Optional[str] = None
) -> str:
    if explicit_category in ("residential", "commercial", "plots_land"):
        return explicit_category
    pt = (property_type or "").lower()
    if any(k in pt for k in ("commercial", "office", "shop")):
        return "commercial"
    if any(k in pt for k in ("plot", "land")):
        return "plots_land"
    return "residential"


def _demo_svg_data_url(title: str, subtitle: str, accent: str = "#0D9488") -> str:
    """Generate a clearly labelled architectural SVG placeholder for demo properties."""
    safe_title = (title[:38] + "...") if len(title) > 41 else title
    safe_sub = (subtitle[:44] + "...") if len(subtitle) > 47 else subtitle
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450" viewBox="0 0 800 450">'
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#0F172A"/><stop offset="100%" stop-color="{accent}"/>'
        f'</linearGradient></defs>'
        f'<rect width="800" height="450" fill="url(#bg)"/>'
        f'<rect x="520" y="120" width="170" height="240" rx="8" fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.2)"/>'
        f'<rect x="560" y="75" width="130" height="285" rx="8" fill="rgba(255,255,255,0.11)" stroke="rgba(255,255,255,0.25)"/>'
        f'<rect x="48" y="42" width="215" height="32" rx="16" fill="#F59E0B"/>'
        f'<text x="155" y="63" font-family="Arial,sans-serif" font-size="13" font-weight="bold" fill="#0F172A" text-anchor="middle">DEMO LISTING · NOT VERIFIED</text>'
        f'<text x="48" y="215" font-family="Arial,sans-serif" font-size="28" font-weight="bold" fill="#FFFFFF">{safe_title}</text>'
        f'<text x="48" y="255" font-family="Arial,sans-serif" font-size="17" fill="#CCFBF1">{safe_sub}</text>'
        f'<text x="48" y="395" font-family="Arial,sans-serif" font-size="13" fill="rgba(255,255,255,0.65)">PropNexa Demonstration Inventory Illustration</text>'
        f"</svg>"
    )
    return "data:image/svg+xml;utf8," + urllib.parse.quote(svg)


def _parse_amenities(raw: str) -> List[str]:
    try:
        parsed = json.loads(raw or "[]")
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except Exception:
        pass
    return []


def _to_property_response(prop: Property) -> PropertyResponse:
    return PropertyResponse(
        id=prop.id,
        agency_id=prop.agency_id,
        property_title=prop.property_title,
        project_name=prop.project_name,
        developer_name=prop.developer_name,
        property_type=prop.property_type,
        listing_purpose=getattr(prop, "listing_purpose", "buy") or "buy",
        property_category=getattr(prop, "property_category", None)
        or infer_property_category(prop.property_type),
        bhk=prop.bhk,
        bathrooms=getattr(prop, "bathrooms", None),
        built_up_area=prop.built_up_area,
        carpet_area=prop.carpet_area,
        price=float(prop.price),
        price_per_sqft=prop.price_per_sqft,
        city=prop.city,
        locality=prop.locality,
        full_address=prop.full_address,
        latitude=prop.latitude,
        longitude=prop.longitude,
        description=prop.description,
        amenities=_parse_amenities(prop.amenities),
        furnishing_status=prop.furnishing_status,
        parking=getattr(prop, "parking", None),
        floor_number=getattr(prop, "floor_number", None),
        total_floors=getattr(prop, "total_floors", None),
        possession_status=prop.possession_status,
        possession_date=prop.possession_date,
        rera_number=prop.rera_number,
        property_status=prop.property_status,
        approval_status=getattr(prop, "approval_status", "approved") or "approved",
        is_published=bool(getattr(prop, "is_published", True)),
        submission_source=getattr(prop, "submission_source", "admin") or "admin",
        owner_name=getattr(prop, "owner_name", None),
        owner_email=getattr(prop, "owner_email", None),
        owner_phone=getattr(prop, "owner_phone", None),
        featured=prop.featured,
        is_demo=prop.is_demo,
        images=[PropertyImageResponse.model_validate(img) for img in prop.images],
        media_assets=[
            PropertyMediaResponse.model_validate(m)
            for m in (getattr(prop, "media_assets", None) or [])
        ],
        created_at=prop.created_at,
        updated_at=prop.updated_at,
    )


def create_property(
    db: Session, agency_id: int, payload: PropertyCreate
) -> PropertyResponse:
    price_per_sqft = payload.price_per_sqft
    if price_per_sqft is None and payload.built_up_area:
        price_per_sqft = round(payload.price / payload.built_up_area, 2)

    prop = Property(
        agency_id=agency_id,
        property_title=payload.property_title.strip(),
        project_name=payload.project_name.strip(),
        developer_name=payload.developer_name.strip() if payload.developer_name else None,
        property_type=payload.property_type,
        listing_purpose=payload.listing_purpose,
        property_category=infer_property_category(
            payload.property_type, payload.property_category
        ),
        bhk=payload.bhk.strip() if payload.bhk else None,
        bathrooms=payload.bathrooms,
        built_up_area=payload.built_up_area,
        carpet_area=payload.carpet_area,
        price=payload.price,
        price_per_sqft=price_per_sqft,
        city=payload.city.strip(),
        locality=payload.locality.strip(),
        full_address=payload.full_address.strip() if payload.full_address else None,
        latitude=payload.latitude,
        longitude=payload.longitude,
        description=payload.description.strip() if payload.description else None,
        amenities=json.dumps([a.strip() for a in payload.amenities if a.strip()]),
        furnishing_status=payload.furnishing_status.strip()
        if payload.furnishing_status
        else None,
        parking=payload.parking.strip() if payload.parking else None,
        floor_number=payload.floor_number,
        total_floors=payload.total_floors,
        possession_status=payload.possession_status,
        possession_date=payload.possession_date.strip()
        if payload.possession_date
        else None,
        rera_number=payload.rera_number.strip() if payload.rera_number else None,
        property_status=payload.property_status,
        approval_status="approved",
        is_published=payload.is_published,
        submission_source="admin",
        featured=payload.featured,
        is_demo=payload.is_demo,
    )
    db.add(prop)
    db.commit()
    db.refresh(prop)
    return _to_property_response(prop)


def list_properties(
    db: Session,
    agency_id: int,
    search: Optional[str] = None,
    city: Optional[str] = None,
    locality: Optional[str] = None,
    property_type: Optional[str] = None,
    bhk: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    possession_status: Optional[str] = None,
    property_status: Optional[str] = None,
    is_demo: Optional[bool] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 12,
) -> PropertyListResponse:
    query = db.query(Property).filter(Property.agency_id == agency_id)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Property.property_title.ilike(term),
                Property.project_name.ilike(term),
                Property.city.ilike(term),
                Property.locality.ilike(term),
            )
        )
    if city and city.strip():
        query = query.filter(Property.city.ilike(f"%{city.strip()}%"))
    if locality and locality.strip():
        query = query.filter(Property.locality.ilike(f"%{locality.strip()}%"))
    if property_type and property_type.strip():
        query = query.filter(Property.property_type == property_type.strip())
    if bhk and bhk.strip():
        query = query.filter(Property.bhk.ilike(f"%{bhk.strip()}%"))
    if min_price is not None:
        query = query.filter(Property.price >= min_price)
    if max_price is not None:
        query = query.filter(Property.price <= max_price)
    if possession_status and possession_status.strip():
        query = query.filter(Property.possession_status == possession_status.strip())
    if property_status and property_status.strip():
        query = query.filter(Property.property_status == property_status.strip())
    if is_demo is not None:
        query = query.filter(Property.is_demo == is_demo)

    total = query.count()

    sort_col = Property.price if sort_by == "price" else Property.created_at
    query = query.order_by(sort_col.asc() if sort_order == "asc" else sort_col.desc())

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size
    rows = query.offset(offset).limit(page_size).all()

    return PropertyListResponse(
        items=[_to_property_response(p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_property(db: Session, agency_id: int, property_id: int) -> PropertyResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )
    return _to_property_response(prop)


def update_property(
    db: Session, agency_id: int, property_id: int, payload: PropertyUpdate
) -> PropertyResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "amenities" in updates and updates["amenities"] is not None:
        updates["amenities"] = json.dumps(
            [a.strip() for a in updates["amenities"] if a.strip()]
        )

    new_built_up = updates.get("built_up_area", prop.built_up_area)
    new_carpet = updates.get("carpet_area", prop.carpet_area)
    if (
        new_built_up is not None
        and new_carpet is not None
        and new_carpet > new_built_up
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Carpet area cannot exceed built-up area.",
        )

    for key, val in updates.items():
        if isinstance(val, str):
            val = val.strip()
        setattr(prop, key, val)

    if (
        "price_per_sqft" not in updates
        and ("price" in updates or "built_up_area" in updates)
        and prop.built_up_area
    ):
        prop.price_per_sqft = round(float(prop.price) / prop.built_up_area, 2)

    db.commit()
    db.refresh(prop)
    return _to_property_response(prop)


def delete_property(db: Session, agency_id: int, property_id: int) -> dict:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )
    db.delete(prop)
    db.commit()
    return {"status": "deleted", "property_id": property_id}


def get_property_summary(db: Session, agency_id: int) -> PropertySummaryResponse:
    rows = db.query(Property).filter(Property.agency_id == agency_id).all()
    total = len(rows)
    available = sum(1 for p in rows if p.property_status == "Available")
    under_construction = sum(
        1 for p in rows if p.property_status == "Under Construction"
    )
    sold = sum(1 for p in rows if p.property_status == "Sold")
    demo_count = sum(1 for p in rows if p.is_demo)
    published_count = sum(
        1 for p in rows if getattr(p, "approval_status", "approved") == "approved" and getattr(p, "is_published", True)
    )
    pending_count = sum(
        1
        for p in rows
        if getattr(p, "approval_status", "approved") in ("pending", "info_requested")
    )
    return PropertySummaryResponse(
        total_properties=total,
        available_properties=available,
        under_construction_properties=under_construction,
        sold_properties=sold,
        demo_properties=demo_count,
        verified_properties=total - demo_count,
        published_properties=published_count,
        pending_approvals_count=pending_count,
    )


def list_pending_approvals(db: Session, agency_id: int) -> List[PropertyResponse]:
    rows = (
        db.query(Property)
        .filter(
            Property.agency_id == agency_id,
            Property.approval_status.in_(["pending", "info_requested"]),
        )
        .order_by(Property.created_at.desc())
        .all()
    )
    return [_to_property_response(p) for p in rows]


def approve_property(
    db: Session, agency_id: int, property_id: int, publish: bool = True
) -> PropertyResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    prop.approval_status = "approved"
    prop.is_published = publish
    if prop.submitted_by_user_id:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=prop.submitted_by_user_id,
                title=f"Property Approved: {prop.property_title}",
                message="Your submitted property listing has been approved and is now live on PropNexa.",
                category="property",
                priority="high",
                link_url=f"/properties/{prop.id}",
            )
        )
    db.commit()
    db.refresh(prop)
    return _to_property_response(prop)


def reject_property(
    db: Session, agency_id: int, property_id: int, reason: Optional[str] = None
) -> PropertyResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    prop.approval_status = "rejected"
    prop.is_published = False
    if prop.submitted_by_user_id:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=prop.submitted_by_user_id,
                title=f"Submission Rejected: {prop.property_title}",
                message=reason or "Your property submission requires updates before publication.",
                category="property",
                priority="medium",
                link_url="/user/submissions",
            )
        )
    db.commit()
    db.refresh(prop)
    return _to_property_response(prop)


def request_info_property(
    db: Session, agency_id: int, property_id: int, reason: Optional[str] = None
) -> PropertyResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    prop.approval_status = "info_requested"
    prop.is_published = False
    if prop.submitted_by_user_id:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=prop.submitted_by_user_id,
                title=f"More Info Requested: {prop.property_title}",
                message=reason or "PropNexa Realty requested additional details or photographs for your property submission.",
                category="property",
                priority="high",
                link_url="/user/submissions",
            )
        )
    db.commit()
    db.refresh(prop)
    return _to_property_response(prop)


def toggle_publish_property(
    db: Session, agency_id: int, property_id: int, is_published: bool
) -> PropertyResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    if is_published and prop.approval_status != "approved":
        prop.approval_status = "approved"
    prop.is_published = is_published
    db.commit()
    db.refresh(prop)
    return _to_property_response(prop)


def upload_property_media(
    db: Session, agency_id: int, property_id: int, payload: PropertyMediaUploadRequest
) -> PropertyMediaResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    mime = payload.mime_type.lower().strip()
    if mime not in ALLOWED_MEDIA_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported media type. Allowed: MP4, WebM, PDF, JPEG, PNG, WebP.",
        )

    raw_b64 = payload.content_base64.strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid base64 payload.")

    if len(raw_bytes) == 0 or len(raw_bytes) > MAX_MEDIA_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Media file must be between 1 byte and 20 MB.",
        )

    ext = ALLOWED_MEDIA_MIME_TYPES[mime]
    target_dir = (PROPERTY_MEDIA_DIR / str(agency_id) / str(property_id)).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"{secrets.token_hex(10)}{ext}"
    (target_dir / file_name).resolve().write_bytes(raw_bytes)

    asset = PropertyMedia(
        property_id=property_id,
        agency_id=agency_id,
        media_type=payload.media_type,
        title=payload.title.strip(),
        file_url=f"/api/properties/assets/{agency_id}/{property_id}/{file_name}",
        mime_type=mime,
        file_size_bytes=len(raw_bytes),
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return PropertyMediaResponse.model_validate(asset)


def add_property_image(
    db: Session,
    agency_id: int,
    property_id: int,
    payload: PropertyImageUploadRequest,
) -> PropertyImageResponse:
    prop = (
        db.query(Property)
        .filter(Property.id == property_id, Property.agency_id == agency_id)
        .first()
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )

    mime = payload.mime_type.lower().strip()
    if mime not in ALLOWED_IMAGE_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type. Allowed formats: JPEG, PNG, WebP.",
        )

    raw_b64 = payload.content_base64.strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]

    try:
        image_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid base64 image payload.",
        )

    if len(image_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image is empty.",
        )
    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image size exceeds the 5 MB limit.",
        )

    ext = ALLOWED_IMAGE_MIME_TYPES[mime]
    target_dir = (PROPERTY_IMAGES_DIR / str(agency_id) / str(property_id)).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"{secrets.token_hex(10)}{ext}"
    file_path = (target_dir / file_name).resolve()
    file_path.write_bytes(image_bytes)

    if payload.is_primary:
        db.query(PropertyImage).filter(
            PropertyImage.property_id == property_id,
            PropertyImage.agency_id == agency_id,
        ).update({"is_primary": False})

    img = PropertyImage(
        property_id=property_id,
        agency_id=agency_id,
        image_url=f"/api/properties/media/{agency_id}/{property_id}/{file_name}",
        caption=payload.caption.strip() if payload.caption else Path(payload.filename).name,
        is_primary=payload.is_primary or len(prop.images) == 0,
        is_demo=prop.is_demo,
        mime_type=mime,
        file_size_bytes=len(image_bytes),
        sort_order=len(prop.images),
    )
    db.add(img)
    db.commit()
    db.refresh(img)
    return PropertyImageResponse.model_validate(img)


def delete_property_image(
    db: Session, agency_id: int, property_id: int, image_id: int
) -> dict:
    img = (
        db.query(PropertyImage)
        .filter(
            PropertyImage.id == image_id,
            PropertyImage.property_id == property_id,
            PropertyImage.agency_id == agency_id,
        )
        .first()
    )
    if img is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property image not found.",
        )
    db.delete(img)
    db.commit()
    return {"status": "deleted", "image_id": image_id}


def seed_demo_properties(db: Session, agency_id: int) -> List[PropertyResponse]:
    """Seed realistic Indian demonstration properties (is_demo=True) for an agency."""
    existing_demo = (
        db.query(Property)
        .filter(Property.agency_id == agency_id, Property.is_demo.is_(True))
        .all()
    )
    if existing_demo:
        return [_to_property_response(p) for p in existing_demo]

    demo_specs = [
        {
            "property_title": "3 BHK Sky Residence at Prestige Lakeside (Demo)",
            "project_name": "Prestige Lakeside Habitat",
            "developer_name": "Prestige Group (Demo)",
            "property_type": "Apartment",
            "bhk": "3 BHK",
            "built_up_area": 1850.0,
            "carpet_area": 1340.0,
            "price": 18500000.0,
            "city": "Bengaluru",
            "locality": "Whitefield",
            "full_address": "Varthur Main Road, Whitefield, Bengaluru 560066",
            "latitude": 12.9569,
            "longitude": 77.7420,
            "description": "Demonstration 3 BHK lake-facing residence with dual balconies, clubhouse access, and proximity to ITPL tech corridor.",
            "amenities": ["Clubhouse", "Swimming Pool", "24/7 Security", "EV Charging", "Gymnasium"],
            "furnishing_status": "Semi-Furnished",
            "possession_status": "Ready to Move",
            "possession_date": "Immediate",
            "rera_number": "PRM/KA/RERA/DEMO/001",
            "property_status": "Available",
            "featured": True,
            "accent": "#0D9488",
        },
        {
            "property_title": "2 BHK Waterfront Apartment at Hiranandani Gardens (Demo)",
            "project_name": "Hiranandani Highland",
            "developer_name": "Hiranandani Developers (Demo)",
            "property_type": "Apartment",
            "bhk": "2 BHK",
            "built_up_area": 1180.0,
            "carpet_area": 860.0,
            "price": 24500000.0,
            "city": "Mumbai",
            "locality": "Powai",
            "full_address": "Central Avenue, Powai, Mumbai 400076",
            "latitude": 19.1197,
            "longitude": 72.9051,
            "description": "Demonstration 2 BHK residence overlooking Powai greens with marble flooring and podium recreation deck.",
            "amenities": ["Podium Garden", "Concierge", "Covered Parking", "Fitness Center"],
            "furnishing_status": "Semi-Furnished",
            "possession_status": "Ready to Move",
            "possession_date": "Immediate",
            "rera_number": "P5180000DEMO02",
            "property_status": "Available",
            "featured": True,
            "accent": "#0F766E",
        },
        {
            "property_title": "4 BHK Courtyard Villa in Baner Hills (Demo)",
            "project_name": "Panchshil Greens Villas",
            "developer_name": "Panchshil Realty (Demo)",
            "property_type": "Villa",
            "bhk": "4 BHK",
            "built_up_area": 3400.0,
            "carpet_area": 2650.0,
            "price": 36000000.0,
            "city": "Pune",
            "locality": "Baner",
            "full_address": "Pancard Club Road, Baner, Pune 411045",
            "latitude": 18.5590,
            "longitude": 73.7868,
            "description": "Demonstration gated-community 4 BHK villa with private lawn, home office suite, and solar water heating.",
            "amenities": ["Private Garden", "Clubhouse", "Tennis Court", "Solar Power", "CCTV"],
            "furnishing_status": "Unfurnished",
            "possession_status": "Under Construction",
            "possession_date": "Dec 2027",
            "rera_number": "P5210000DEMO03",
            "property_status": "Under Construction",
            "featured": False,
            "accent": "#B45309",
        },
        {
            "property_title": "3 BHK High-Rise Suite at My Home Kokapet (Demo)",
            "project_name": "My Home Tarkshya",
            "developer_name": "My Home Constructions (Demo)",
            "property_type": "Apartment",
            "bhk": "3 BHK",
            "built_up_area": 1950.0,
            "carpet_area": 1410.0,
            "price": 16200000.0,
            "city": "Hyderabad",
            "locality": "Kokapet",
            "full_address": "Neopolis Road, Kokapet, Hyderabad 500075",
            "latitude": 17.3944,
            "longitude": 78.3347,
            "description": "Demonstration high-rise 3 BHK apartment minutes from Financial District and ORR Exit 1.",
            "amenities": ["Sky Lounge", "Indoor Badminton", "Jogging Track", "Power Backup"],
            "furnishing_status": "Unfurnished",
            "possession_status": "Under Construction",
            "possession_date": "Aug 2027",
            "rera_number": "P0240000DEMO04",
            "property_status": "Under Construction",
            "featured": False,
            "accent": "#115E59",
        },
        {
            "property_title": "Residential Corner Plot in DLF Phase 5 (Demo)",
            "project_name": "DLF Garden Enclave",
            "developer_name": "DLF Homes (Demo)",
            "property_type": "Plot",
            "bhk": None,
            "built_up_area": 2400.0,
            "carpet_area": 2400.0,
            "price": 42000000.0,
            "city": "Gurugram",
            "locality": "Golf Course Extension",
            "full_address": "Sector 54, Golf Course Extension Road, Gurugram 122011",
            "latitude": 28.4310,
            "longitude": 77.1052,
            "description": "Demonstration north-east facing freehold residential plot with 18m internal road and underground utilities.",
            "amenities": ["Gated Entry", "Underground Cabling", "Park Facing", "Water Supply"],
            "furnishing_status": "Unfurnished",
            "possession_status": "Ready to Move",
            "possession_date": "Immediate",
            "rera_number": "RC/REP/HARERA/DEMO05",
            "property_status": "Available",
            "featured": False,
            "accent": "#1E293B",
        },
        {
            "property_title": "Grade-A Commercial Office Floor at OMR Tech Park (Demo)",
            "project_name": "Brigade World Trade OMR",
            "developer_name": "Brigade Enterprises (Demo)",
            "property_type": "Commercial Property",
            "bhk": None,
            "built_up_area": 4200.0,
            "carpet_area": 3250.0,
            "price": 39500000.0,
            "city": "Chennai",
            "locality": "Perungudi OMR",
            "full_address": "Old Mahabalipuram Road, Perungudi, Chennai 600096",
            "latitude": 12.9654,
            "longitude": 80.2461,
            "description": "Demonstration Grade-A commercial office space with 100% DG backup, metro connectivity, and LEED Gold design.",
            "amenities": ["100% Power Backup", "Cafeteria", "6 High-Speed Lifts", "Access Control"],
            "furnishing_status": "Bare Shell",
            "possession_status": "Ready to Move",
            "possession_date": "Immediate",
            "rera_number": "TN/29/Building/DEMO06",
            "property_status": "Sold",
            "featured": False,
            "accent": "#334155",
        },
    ]

    demo_stock_by_type = {
        "Apartment": [
            "/api/public/stock-photos/apartment/apartment_01.jpg",
            "/api/public/stock-photos/apartment/apartment_02.jpg",
            "/api/public/stock-photos/amenities/amenities_01.jpg",
        ],
        "Villa": [
            "/api/public/stock-photos/villa/villa_01.jpg",
            "/api/public/stock-photos/villa/villa_02.jpg",
            "/api/public/stock-photos/amenities/amenities_04.jpg",
        ],
        "Plot": [
            "/api/public/stock-photos/plot/plot_01.jpg",
            "/api/public/stock-photos/plot/plot_03.jpg",
            "/api/public/stock-photos/plot/plot_04.jpg",
        ],
        "Commercial Property": [
            "/api/public/stock-photos/commercial/commercial_01.jpg",
            "/api/public/stock-photos/office/office_01.jpg",
            "/api/public/stock-photos/commercial/commercial_02.jpg",
        ],
    }

    created: List[PropertyResponse] = []
    for idx, spec in enumerate(demo_specs):
        spec.pop("accent", None)
        prop = Property(
            agency_id=agency_id,
            property_title=spec["property_title"],
            project_name=spec["project_name"],
            developer_name=spec["developer_name"],
            property_type=spec["property_type"],
            listing_purpose="buy",
            property_category=infer_property_category(spec["property_type"]),
            bhk=spec["bhk"],
            built_up_area=spec["built_up_area"],
            carpet_area=spec["carpet_area"],
            price=spec["price"],
            price_per_sqft=round(spec["price"] / spec["built_up_area"], 2),
            city=spec["city"],
            locality=spec["locality"],
            full_address=spec["full_address"],
            latitude=spec["latitude"],
            longitude=spec["longitude"],
            description=spec["description"],
            amenities=json.dumps(spec["amenities"]),
            furnishing_status=spec["furnishing_status"],
            possession_status=spec["possession_status"],
            possession_date=spec["possession_date"],
            rera_number=spec["rera_number"],
            property_status=spec["property_status"],
            approval_status="approved",
            is_published=True,
            submission_source="admin",
            featured=spec["featured"],
            is_demo=True,
        )
        db.add(prop)
        db.flush()

        stock_gallery = demo_stock_by_type.get(
            spec["property_type"],
            demo_stock_by_type["Apartment"],
        )
        # Rotate primary image when multiple apartments exist
        rotated_idx = idx % len(stock_gallery)
        ordered_urls = [stock_gallery[rotated_idx]] + [
            u for j, u in enumerate(stock_gallery) if j != rotated_idx
        ]
        for s_ord, img_url in enumerate(ordered_urls):
            db.add(
                PropertyImage(
                    property_id=prop.id,
                    agency_id=agency_id,
                    image_url=img_url,
                    caption=f"Representative photograph — {spec['project_name']}",
                    is_primary=(s_ord == 0),
                    is_demo=True,
                    mime_type="image/jpeg",
                    sort_order=s_ord,
                )
            )
        db.flush()
        db.refresh(prop)
        created.append(_to_property_response(prop))

    db.commit()
    return created
