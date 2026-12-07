import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Callable, List, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.models.agency import Agency
from app.models.user import User
from app.schemas.auth import (
    AgencyResponse,
    AgencyUpdateRequest,
    AgencyUserCreateRequest,
    BuyerRegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    UserRole,
)

_bearer_scheme = HTTPBearer(auto_error=False)
_PBKDF2_ITERATIONS = 120_000
_VALID_ROLES = {"admin", "buyer", "sales_manager", "sales_rep"}


class TokenExpiredError(ValueError):
    """Raised when a JWT token has passed its expiration timestamp."""


class InvalidTokenError(ValueError):
    """Raised when a JWT token is malformed or has an invalid signature."""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), _PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), iterations
    )
    return hmac.compare_digest(dk.hex(), expected_hex)


def create_access_token(
    user_id: int,
    email: str,
    role: str,
    settings: Settings,
    agency_id: Optional[int] = None,
    expires_delta_seconds: Optional[int] = None,
) -> str:
    """Create an HS256-signed JWT access token."""
    now = int(time.time())
    ttl = (
        expires_delta_seconds
        if expires_delta_seconds is not None
        else settings.jwt_expire_minutes * 60
    )
    exp = now + ttl
    header = {"alg": settings.jwt_algorithm, "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "agency_id": agency_id,
        "iat": now,
        "exp": exp,
    }
    signing_input = (
        f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))}."
        f"{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))}"
    )
    sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def decode_access_token(token: str, settings: Settings) -> dict:
    """Decode and validate an HS256 JWT token, distinguishing expiry from tampering."""
    parts = token.split(".")
    if len(parts) != 3:
        raise InvalidTokenError("Invalid token format")
    try:
        signing_input = f"{parts[0]}.{parts[1]}"
        expected_sig = hmac.new(
            settings.jwt_secret_key.encode("utf-8"),
            signing_input.encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual_sig = _b64url_decode(parts[2])
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise InvalidTokenError("Invalid token signature")
        payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except InvalidTokenError:
        raise
    except Exception as exc:
        raise InvalidTokenError("Malformed token payload") from exc

    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < int(time.time()):
        raise TokenExpiredError("Token has expired")
    if "sub" not in payload:
        raise InvalidTokenError("Token missing subject")
    return payload


def _normalize_role(raw_role: str) -> UserRole:
    if raw_role == "admin":
        return "admin"
    if raw_role == "buyer":
        return "buyer"
    if raw_role == "sales_manager":
        return "sales_manager"
    return "sales_rep"


def get_primary_agency(db: Session, settings: Optional[Settings] = None) -> Agency:
    """Resolve PropNexa's single primary real estate agency for public marketplace & buyer accounts."""
    cfg = settings or get_settings()
    if cfg.primary_agency_id:
        explicit = db.query(Agency).filter(Agency.id == cfg.primary_agency_id).first()
        if explicit is not None:
            return explicit

    propnexa_named = (
        db.query(Agency)
        .filter(func.lower(Agency.agency_name) == "propnexa realty")
        .first()
    )
    if propnexa_named is not None:
        return propnexa_named

    from app.models.property import Property

    first_with_props = (
        db.query(Agency)
        .join(Property, Property.agency_id == Agency.id)
        .filter(Property.approval_status == "approved", Property.is_published == True)
        .order_by(Agency.id.asc())
        .first()
    )
    if first_with_props is not None:
        return first_with_props

    first_agency = db.query(Agency).order_by(Agency.id.asc()).first()
    if first_agency is not None:
        return first_agency

    created = Agency(agency_name="PropNexa Realty", subscription_status="active")
    db.add(created)
    db.commit()
    db.refresh(created)
    return created


def _ensure_user_agency(db: Session, user: User) -> Agency:
    if user.agency_id is not None:
        agency = db.query(Agency).filter(Agency.id == user.agency_id).first()
        if agency is not None:
            return agency

    agency_name = (user.company or "").strip() or "PropNexa Default Agency"
    agency = (
        db.query(Agency)
        .filter(func.lower(Agency.agency_name) == agency_name.lower())
        .first()
    )
    if agency is None:
        agency = Agency(agency_name=agency_name, email=user.email)
        db.add(agency)
        db.flush()
    user.agency_id = agency.id
    db.commit()
    db.refresh(user)
    return agency


def _to_user_response(user: User, agency_name: str = "") -> UserResponse:
    return UserResponse(
        id=user.id,
        agency_id=user.agency_id or 0,
        agency_name=agency_name or user.company,
        email=user.email,
        name=user.name,
        company=user.company,
        role=_normalize_role(user.role),
        created_at=user.created_at,
    )


def register_buyer(db: Session, payload: BuyerRegisterRequest) -> RegisterResponse:
    normalized_email = payload.email.strip().lower()
    if "@" not in normalized_email or "." not in normalized_email.split("@", 1)[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid email address.",
        )
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    agency = get_primary_agency(db)
    user = User(
        agency_id=agency.id,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        company=agency.agency_name,
        role="buyer",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return RegisterResponse(
        message="Account created successfully. Please sign in.",
        user=_to_user_response(user, agency.agency_name),
    )


def register_user(db: Session, payload: UserRegisterRequest) -> RegisterResponse:
    effective_company = (payload.company or payload.agency_name or "").strip()
    if payload.account_type == "buyer" or (
        not effective_company and payload.account_type != "admin"
    ):
        return register_buyer(
            db,
            BuyerRegisterRequest(
                name=payload.name,
                email=payload.email,
                password=payload.password,
            ),
        )

    normalized_email = payload.email.strip().lower()
    if "@" not in normalized_email or "." not in normalized_email.split("@", 1)[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid email address.",
        )
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    agency_name = effective_company or f"{payload.name.strip()} Realty"
    agency = (
        db.query(Agency)
        .filter(func.lower(Agency.agency_name) == agency_name.lower())
        .first()
    )
    is_new_agency = agency is None
    if agency is None:
        agency = Agency(
            agency_name=agency_name,
            email=normalized_email,
            subscription_status="active",
        )
        db.add(agency)
        db.flush()

    user = User(
        agency_id=agency.id,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        company=agency.agency_name,
        role="admin" if is_new_agency else "sales_rep",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return RegisterResponse(
        message="Account created successfully. Please sign in.",
        user=_to_user_response(user, agency.agency_name),
    )


def authenticate_user(
    db: Session,
    payload: UserLoginRequest,
    settings: Settings,
    portal: Optional[str] = None,
) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    normalized_role = _normalize_role(user.role)
    if portal == "user" and normalized_role != "buyer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agency accounts must sign in through the Admin Login portal (/admin/login).",
        )
    if portal == "admin" and normalized_role == "buyer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to authorized PropNexa Agency Admin accounts. Please use User Login.",
        )

    agency = _ensure_user_agency(db, user)
    expires_in = settings.jwt_expire_minutes * 60
    token = create_access_token(
        user.id, user.email, user.role, settings, agency_id=agency.id
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=_to_user_response(user, agency.agency_name),
    )


def list_users(db: Session, agency_id: int) -> List[UserResponse]:
    agency = db.query(Agency).filter(Agency.id == agency_id).first()
    agency_name = agency.agency_name if agency else ""
    users = (
        db.query(User)
        .filter(User.agency_id == agency_id)
        .order_by(User.id.asc())
        .all()
    )
    return [_to_user_response(u, agency_name) for u in users]


def create_agency_user(
    db: Session, payload: AgencyUserCreateRequest, agency_id: int
) -> UserResponse:
    normalized_email = payload.email.strip().lower()
    if "@" not in normalized_email or "." not in normalized_email.split("@", 1)[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid email address.",
        )
    if db.query(User).filter(User.email == normalized_email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    agency = db.query(Agency).filter(Agency.id == agency_id).first()
    if agency is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agency not found.",
        )
    user = User(
        agency_id=agency.id,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        company=agency.agency_name,
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _to_user_response(user, agency.agency_name)


def update_user_role(
    db: Session, user_id: int, role: UserRole, actor_agency_id: int
) -> UserResponse:
    if role not in _VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported role.",
        )
    user = (
        db.query(User)
        .filter(User.id == user_id, User.agency_id == actor_agency_id)
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found in your agency.",
        )
    user.role = role
    db.commit()
    db.refresh(user)
    agency = db.query(Agency).filter(Agency.id == actor_agency_id).first()
    return _to_user_response(user, agency.agency_name if agency else "")


def get_agency(db: Session, agency_id: int) -> AgencyResponse:
    agency = db.query(Agency).filter(Agency.id == agency_id).first()
    if agency is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agency not found.",
        )
    return AgencyResponse.model_validate(agency)


def update_agency(
    db: Session, agency_id: int, payload: AgencyUpdateRequest
) -> AgencyResponse:
    agency = db.query(Agency).filter(Agency.id == agency_id).first()
    if agency is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agency not found.",
        )
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(agency, field, value)
    db.commit()
    db.refresh(agency)
    return AgencyResponse.model_validate(agency)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials, settings)
        user_id = int(payload["sub"])
    except TokenExpiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    agency = _ensure_user_agency(db, user)
    token_agency_id = payload.get("agency_id")
    if token_agency_id is not None and int(token_agency_id) != agency.id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agency session.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _to_user_response(user, agency.agency_name)


def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Optional[UserResponse]:
    if credentials is None or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials, settings)
        user_id = int(payload["sub"])
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            return None
        agency = _ensure_user_agency(db, user)
        return _to_user_response(user, agency.agency_name)
    except Exception:
        return None


def require_roles(*allowed_roles: UserRole) -> Callable[..., UserResponse]:
    """Reusable FastAPI dependency enforcing role-based access control."""

    def _role_checker(
        current_user: UserResponse = Depends(get_current_user),
    ) -> UserResponse:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _role_checker


def change_password(
    db: Session, user_id: int, current_password: str, new_password: str
) -> dict:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    user.password_hash = hash_password(new_password)
    db.commit()
    return {"success": True, "message": "Password updated successfully."}


def create_password_reset_token(user: User, settings: Settings, ttl_minutes: int = 30) -> str:
    now = int(time.time())
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "purpose": "pwd_reset",
        "iat": now,
        "exp": now + ttl_minutes * 60,
    }
    header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}"
    sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def request_user_password_reset(db: Session, email: str, settings: Settings) -> dict:
    normalized = email.strip().lower()
    user = db.query(User).filter(User.email == normalized, User.role == "buyer").first()
    if user is None:
        return {
            "success": True,
            "email_sent": False,
            "message": "If a registered User account matches that email, password recovery instructions apply. Agency Admin resets are handled internally.",
        }

    # Check if agency email integration is actively configured; never falsely claim an email was sent
    email_sent = False
    try:
        from app.models.integration import AgencyIntegration

        email_integ = (
            db.query(AgencyIntegration)
            .filter(
                AgencyIntegration.agency_id == user.agency_id,
                AgencyIntegration.provider.in_(["email", "smtp", "sendgrid", "resend"]),
                AgencyIntegration.is_enabled == True,
            )
            .first()
        )
        if email_integ is not None and email_integ.status == "connected":
            token = create_password_reset_token(user, settings)
            from app.services import communication_service

            communication_service.send_email_message(
                db=db,
                agency_id=user.agency_id,
                to_email=user.email,
                subject="PropNexa Password Reset Code",
                body=f"Your PropNexa User password reset token is:\n\n{token}\n\nValid for 30 minutes.",
            )
            email_sent = True
    except Exception:
        email_sent = False

    if not email_sent:
        return {
            "success": True,
            "email_sent": False,
            "message": "Email delivery provider is not configured on this server. Please contact PropNexa Realty support or sign in to Settings to update your password.",
        }
    return {
        "success": True,
        "email_sent": True,
        "message": "Password reset instructions have been sent to your registered email.",
    }


def reset_user_password(
    db: Session, email: str, reset_token: str, new_password: str, settings: Settings
) -> dict:
    try:
        payload = decode_access_token(reset_token.strip(), settings)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
    if payload.get("purpose") != "pwd_reset":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password reset token.",
        )
    normalized = email.strip().lower()
    user = (
        db.query(User)
        .filter(
            User.id == int(payload["sub"]),
            User.email == normalized,
            User.role == "buyer",
        )
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account not found for reset token.",
        )
    user.password_hash = hash_password(new_password)
    db.commit()
    return {"success": True, "message": "Password has been reset. Please sign in."}
