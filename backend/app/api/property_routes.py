from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from pydantic import BaseModel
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
    SimilarPropertiesResponse,
)
from app.services import auth_service, matching_service, property_service

property_router = APIRouter(prefix="/api/properties", tags=["Properties"])


@property_router.get("/summary", response_model=PropertySummaryResponse)
def get_properties_summary(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> PropertySummaryResponse:
    return property_service.get_property_summary(db, current_user.agency_id)


@property_router.post(
    "/demo/seed",
    response_model=List[PropertyResponse],
    status_code=status.HTTP_201_CREATED,
)
def seed_demo_inventory(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> List[PropertyResponse]:
    return property_service.seed_demo_properties(db, current_user.agency_id)


@property_router.get("/media/{agency_id}/{property_id}/{filename}")
def get_property_image_file(agency_id: int, property_id: int, filename: str):
    base_dir = property_service.PROPERTY_IMAGES_DIR.resolve()
    target = (base_dir / str(agency_id) / str(property_id) / filename).resolve()
    if base_dir not in target.parents or not target.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found.",
        )
    return FileResponse(target)


@property_router.get("/assets/{agency_id}/{property_id}/{filename}")
def get_property_media_asset(agency_id: int, property_id: int, filename: str):
    base_dir = property_service.PROPERTY_MEDIA_DIR.resolve()
    target = (base_dir / str(agency_id) / str(property_id) / filename).resolve()
    if base_dir not in target.parents or not target.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media asset not found.",
        )
    return FileResponse(target)


@property_router.get("/pending-approvals", response_model=List[PropertyResponse])
def get_pending_property_approvals(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> List[PropertyResponse]:
    return property_service.list_pending_approvals(db, current_user.agency_id)


@property_router.post(
    "",
    response_model=PropertyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_property(
    payload: PropertyCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyResponse:
    return property_service.create_property(db, current_user.agency_id, payload)


@property_router.get("", response_model=PropertyListResponse)
def list_properties(
    search: Optional[str] = Query(default=None, max_length=160),
    city: Optional[str] = Query(default=None, max_length=100),
    locality: Optional[str] = Query(default=None, max_length=160),
    property_type: Optional[str] = Query(default=None, max_length=60),
    bhk: Optional[str] = Query(default=None, max_length=24),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    possession_status: Optional[str] = Query(default=None, max_length=60),
    property_status: Optional[str] = Query(default=None, max_length=40),
    is_demo: Optional[bool] = Query(default=None),
    sort_by: str = Query(default="created_at", pattern="^(created_at|price)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> PropertyListResponse:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_price cannot be greater than max_price.",
        )
    return property_service.list_properties(
        db=db,
        agency_id=current_user.agency_id,
        search=search,
        city=city,
        locality=locality,
        property_type=property_type,
        bhk=bhk,
        min_price=min_price,
        max_price=max_price,
        possession_status=possession_status,
        property_status=property_status,
        is_demo=is_demo,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@property_router.get("/search", response_model=PropertyListResponse)
def search_properties(
    q: Optional[str] = Query(default=None, max_length=160),
    search: Optional[str] = Query(default=None, max_length=160),
    city: Optional[str] = Query(default=None, max_length=100),
    locality: Optional[str] = Query(default=None, max_length=160),
    property_type: Optional[str] = Query(default=None, max_length=60),
    bhk: Optional[str] = Query(default=None, max_length=24),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_area: Optional[float] = Query(default=None, ge=0),
    max_area: Optional[float] = Query(default=None, ge=0),
    furnishing_status: Optional[str] = Query(default=None, max_length=60),
    possession_status: Optional[str] = Query(default=None, max_length=60),
    property_status: Optional[str] = Query(default=None, max_length=40),
    featured: Optional[bool] = Query(default=None),
    is_demo: Optional[bool] = Query(default=None),
    sort_by: str = Query(
        default="created_at",
        pattern="^(created_at|price|area|built_up_area|relevance)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> PropertyListResponse:
    query_term = q or search
    return matching_service.search_properties_advanced(
        db=db,
        agency_id=current_user.agency_id,
        query_str=query_term,
        city=city,
        locality=locality,
        property_type=property_type,
        bhk=bhk,
        min_price=min_price,
        max_price=max_price,
        min_area=min_area,
        max_area=max_area,
        furnishing_status=furnishing_status,
        possession_status=possession_status,
        property_status=property_status,
        featured=featured,
        is_demo=is_demo,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@property_router.get("/{property_id}/similar", response_model=SimilarPropertiesResponse)
@property_router.get("/{property_id}/recommendations", response_model=SimilarPropertiesResponse)
def get_similar_properties(
    property_id: int,
    limit: int = Query(default=4, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> SimilarPropertiesResponse:
    return matching_service.find_similar_properties(
        db=db,
        agency_id=current_user.agency_id,
        property_id=property_id,
        limit=limit,
    )


@property_router.get("/{property_id}", response_model=PropertyResponse)
def get_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> PropertyResponse:
    return property_service.get_property(db, current_user.agency_id, property_id)


@property_router.put("/{property_id}", response_model=PropertyResponse)
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyResponse:
    return property_service.update_property(
        db, current_user.agency_id, property_id, payload
    )


@property_router.delete("/{property_id}")
def delete_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin")),
) -> dict:
    return property_service.delete_property(db, current_user.agency_id, property_id)


@property_router.post(
    "/{property_id}/images",
    response_model=PropertyImageResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_property_image(
    property_id: int,
    payload: PropertyImageUploadRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyImageResponse:
    return property_service.add_property_image(
        db, current_user.agency_id, property_id, payload
    )


class PublishToggleRequest(BaseModel):
    is_published: bool


class RejectPropertyRequest(BaseModel):
    reason: Optional[str] = None


@property_router.post("/{property_id}/approve", response_model=PropertyResponse)
def approve_property(
    property_id: int,
    publish: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyResponse:
    return property_service.approve_property(
        db=db, agency_id=current_user.agency_id, property_id=property_id, publish=publish
    )


@property_router.post("/{property_id}/reject", response_model=PropertyResponse)
def reject_property(
    property_id: int,
    payload: Optional[RejectPropertyRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyResponse:
    return property_service.reject_property(
        db=db,
        agency_id=current_user.agency_id,
        property_id=property_id,
        reason=payload.reason if payload else None,
    )


@property_router.post("/{property_id}/request-info", response_model=PropertyResponse)
def request_info_property(
    property_id: int,
    payload: Optional[RejectPropertyRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyResponse:
    return property_service.request_info_property(
        db=db,
        agency_id=current_user.agency_id,
        property_id=property_id,
        reason=payload.reason if payload else None,
    )


@property_router.patch("/{property_id}/publish", response_model=PropertyResponse)
def toggle_publish_property(
    property_id: int,
    payload: PublishToggleRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyResponse:
    return property_service.toggle_publish_property(
        db=db,
        agency_id=current_user.agency_id,
        property_id=property_id,
        is_published=payload.is_published,
    )


@property_router.post(
    "/{property_id}/media",
    response_model=PropertyMediaResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_property_media(
    property_id: int,
    payload: PropertyMediaUploadRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> PropertyMediaResponse:
    return property_service.upload_property_media(
        db=db, agency_id=current_user.agency_id, property_id=property_id, payload=payload
    )


@property_router.delete("/{property_id}/images/{image_id}")
def delete_property_image(
    property_id: int,
    image_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> dict:
    return property_service.delete_property_image(
        db, current_user.agency_id, property_id, image_id
    )
