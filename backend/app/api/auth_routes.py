from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.auth import (
    AgencyResponse,
    AgencyUpdateRequest,
    AgencyUserCreateRequest,
    BuyerRegisterRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    RegisterResponse,
    ResetPasswordRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    UserRoleUpdateRequest,
)
from app.services import auth_service

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication & Agency"])


@auth_router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    return auth_service.register_user(db, payload)


@auth_router.post(
    "/buyer/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_buyer(
    payload: BuyerRegisterRequest,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    return auth_service.register_buyer(db, payload)


@auth_router.post(
    "/user/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user_account(
    payload: BuyerRegisterRequest,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    return auth_service.register_buyer(db, payload)


@auth_router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    return auth_service.authenticate_user(db, payload, settings)


@auth_router.post("/user/login", response_model=TokenResponse)
def user_login(
    payload: UserLoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    return auth_service.authenticate_user(db, payload, settings, portal="user")


@auth_router.post("/admin/login", response_model=TokenResponse)
def admin_login(
    payload: UserLoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    return auth_service.authenticate_user(db, payload, settings, portal="admin")


@auth_router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return auth_service.request_user_password_reset(db, payload.email, settings)


@auth_router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return auth_service.reset_user_password(
        db=db,
        email=payload.email,
        reset_token=payload.reset_token,
        new_password=payload.new_password,
        settings=settings,
    )


@auth_router.get("/me", response_model=UserResponse)
def me(current_user: UserResponse = Depends(auth_service.get_current_user)) -> UserResponse:
    return current_user


@auth_router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.get_current_user),
) -> dict:
    return auth_service.change_password(
        db=db,
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )


@auth_router.get("/users", response_model=List[UserResponse])
def list_workspace_users(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> List[UserResponse]:
    return auth_service.list_users(db, current_user.agency_id)


@auth_router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_workspace_user(
    payload: AgencyUserCreateRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin")),
) -> UserResponse:
    return auth_service.create_agency_user(db, payload, current_user.agency_id)


@auth_router.patch("/users/{user_id}/role", response_model=UserResponse)
def change_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin")),
) -> UserResponse:
    return auth_service.update_user_role(
        db, user_id, payload.role, current_user.agency_id
    )


@auth_router.get("/agency", response_model=AgencyResponse)
def get_my_agency(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> AgencyResponse:
    return auth_service.get_agency(db, current_user.agency_id)


@auth_router.put("/agency", response_model=AgencyResponse)
def update_my_agency(
    payload: AgencyUpdateRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin")),
) -> AgencyResponse:
    return auth_service.update_agency(db, current_user.agency_id, payload)
