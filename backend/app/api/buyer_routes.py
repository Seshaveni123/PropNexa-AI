from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.crm import AppointmentResponse
from app.schemas.marketplace import (
    BuyerEnquiryItem,
    BuyerOverviewResponse,
    BuyerProfileUpdateRequest,
    SavedSearchCreateRequest,
    SavedSearchResponse,
)
from app.schemas.property import PropertyResponse
from app.services import auth_service, marketplace_service

buyer_router = APIRouter(prefix="/api/buyer", tags=["Buyer Portal"])


@buyer_router.get("/overview", response_model=BuyerOverviewResponse)
def get_buyer_overview(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> BuyerOverviewResponse:
    return marketplace_service.get_buyer_overview(db, current_user)


@buyer_router.get("/profile", response_model=UserResponse)
def get_buyer_profile(
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> UserResponse:
    return current_user


@buyer_router.put("/profile", response_model=UserResponse)
def update_buyer_profile(
    payload: BuyerProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> UserResponse:
    return marketplace_service.update_buyer_profile(db, current_user, payload.name)


@buyer_router.get("/saved-properties", response_model=List[PropertyResponse])
def list_saved_properties(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> List[PropertyResponse]:
    return marketplace_service.list_saved_properties(db, current_user)


@buyer_router.post(
    "/saved-properties/{property_id}",
    status_code=status.HTTP_201_CREATED,
)
def save_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> dict:
    return marketplace_service.save_property(db, current_user, property_id)


@buyer_router.delete("/saved-properties/{property_id}")
def unsave_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> dict:
    return marketplace_service.unsave_property(db, current_user, property_id)


@buyer_router.get("/enquiries", response_model=List[BuyerEnquiryItem])
def list_buyer_enquiries(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> List[BuyerEnquiryItem]:
    return marketplace_service.list_buyer_enquiries(db, current_user)


@buyer_router.get("/appointments", response_model=List[AppointmentResponse])
def list_buyer_appointments(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> List[AppointmentResponse]:
    return marketplace_service.list_buyer_appointments(db, current_user)


@buyer_router.get("/searches", response_model=List[SavedSearchResponse])
def list_saved_searches(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> List[SavedSearchResponse]:
    return marketplace_service.list_saved_searches(db, current_user)


@buyer_router.post(
    "/searches",
    response_model=SavedSearchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_saved_search(
    payload: SavedSearchCreateRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> SavedSearchResponse:
    return marketplace_service.create_saved_search(db, current_user, payload)


@buyer_router.delete("/searches/{search_id}")
def delete_saved_search(
    search_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> dict:
    return marketplace_service.delete_saved_search(db, current_user, search_id)


@buyer_router.get("/submissions", response_model=List[PropertyResponse])
def list_buyer_submissions(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("buyer")),
) -> List[PropertyResponse]:
    return marketplace_service.list_buyer_submissions(db, current_user)
