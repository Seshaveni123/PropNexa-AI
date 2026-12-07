from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

UserRole = Literal["admin", "buyer", "sales_manager", "sales_rep"]


class UserRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    company: str = Field(default="", max_length=160)
    agency_name: str = Field(default="", max_length=160)
    password: str = Field(min_length=8, max_length=128)
    account_type: Optional[Literal["buyer", "admin"]] = None


class BuyerRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    reset_token: str = Field(min_length=10, max_length=1024)
    new_password: str = Field(min_length=8, max_length=128)


class AgencyUserCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["sales_manager", "sales_rep"] = "sales_rep"


class UserLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserRoleUpdateRequest(BaseModel):
    role: UserRole


class UserResponse(BaseModel):
    id: int
    agency_id: int
    agency_name: str = ""
    email: str
    name: str
    company: str
    role: UserRole
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class RegisterResponse(BaseModel):
    message: str
    user: UserResponse


class AgencyResponse(BaseModel):
    id: int
    agency_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    logo: Optional[str] = None
    subscription_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgencyUpdateRequest(BaseModel):
    agency_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=50)
    address: Optional[str] = Field(default=None, max_length=500)
    city: Optional[str] = Field(default=None, max_length=100)
    logo: Optional[str] = Field(default=None, max_length=500)
