import base64
import hashlib
import json
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet, InvalidToken

from app.config import Settings, get_settings


def _derive_fernet(settings: Optional[Settings] = None) -> Fernet:
    cfg = settings or get_settings()
    raw_secret = (cfg.integration_encryption_key or cfg.jwt_secret_key or "propnexa-dev-key").encode("utf-8")
    digest = hashlib.sha256(raw_secret).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_credentials(payload: Dict[str, Any], settings: Optional[Settings] = None) -> str:
    """Encrypt provider credentials dictionary at rest using Fernet authenticated encryption."""
    fernet = _derive_fernet(settings)
    serialized = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return fernet.encrypt(serialized).decode("ascii")


def decrypt_credentials(token: Optional[str], settings: Optional[Settings] = None) -> Dict[str, Any]:
    """Decrypt stored provider credentials safely; returns {} when missing or invalid."""
    if not token:
        return {}
    fernet = _derive_fernet(settings)
    try:
        raw = fernet.decrypt(token.encode("ascii"))
        parsed = json.loads(raw.decode("utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except (InvalidToken, ValueError, TypeError):
        return {}


def mask_secret(value: Optional[str]) -> Optional[str]:
    """Return a masked placeholder for UI display; never leak raw credentials."""
    if not value:
        return None
    s = str(value).strip()
    if len(s) <= 6:
        return "******"
    return f"{'*' * 8}{s[-4:]}"
