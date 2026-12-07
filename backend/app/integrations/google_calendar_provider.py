import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_CALENDAR_API_BASE = "https://www.googleapis.com/calendar/v3"

# Least-privilege scopes: only manage calendar events & verify account email label
CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/userinfo.email",
]


class GoogleCalendarError(Exception):
    """Raised when Google OAuth or Calendar API synchronization fails."""


class GoogleCalendarProvider:
    """Official Google OAuth 2.0 & Calendar v3 REST provider adapter."""

    def __init__(self, http_client: Optional[httpx.Client] = None):
        self._http_client = http_client

    @staticmethod
    def sign_oauth_state(agency_id: int, user_id: int, secret_key: str) -> str:
        payload = {
            "agency_id": agency_id,
            "user_id": user_id,
            "nonce": secrets.token_hex(8),
            "exp": int(time.time()) + 600,
        }
        raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
        sig = hmac.new(secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{raw}.{sig}"

    @staticmethod
    def verify_oauth_state(state_token: str, secret_key: str) -> Dict[str, Any]:
        if not state_token or "." not in state_token:
            raise GoogleCalendarError("Invalid OAuth state parameter.")
        raw, sig = state_token.split(".", 1)
        expected = hmac.new(secret_key.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise GoogleCalendarError("OAuth state signature verification failed.")
        try:
            payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8"))
        except Exception as exc:
            raise GoogleCalendarError("Malformed OAuth state payload.") from exc
        if int(payload.get("exp", 0)) < int(time.time()):
            raise GoogleCalendarError("OAuth state has expired. Please retry connecting.")
        return payload

    def build_authorization_url(
        self, client_id: str, redirect_uri: str, state: str
    ) -> str:
        if not client_id:
            raise GoogleCalendarError("Google OAuth Client ID is not configured.")
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(CALENDAR_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
        }
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    def _post_form(self, url: str, data: Dict[str, str]) -> Dict[str, Any]:
        try:
            if self._http_client is not None:
                resp = self._http_client.post(url, data=data, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(url, data=data)
            parsed = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                msg = parsed.get("error_description") or parsed.get("error") or f"HTTP {resp.status_code}"
                raise GoogleCalendarError(f"Google OAuth error: {msg}")
            return parsed if isinstance(parsed, dict) else {}
        except GoogleCalendarError:
            raise
        except Exception as exc:
            raise GoogleCalendarError(f"Google OAuth request failed: {type(exc).__name__}") from exc

    def _calendar_request(
        self,
        method: str,
        url: str,
        access_token: str,
        json_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.request(method, url, headers=headers, json=json_payload, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.request(method, url, headers=headers, json=json_payload)
            if resp.status_code == 204:
                return {"status": "deleted"}
            parsed = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                err_msg = (
                    parsed.get("error", {}).get("message")
                    if isinstance(parsed, dict)
                    else None
                ) or f"Google Calendar API error (HTTP {resp.status_code})"
                raise GoogleCalendarError(err_msg)
            return parsed if isinstance(parsed, dict) else {}
        except GoogleCalendarError:
            raise
        except Exception as exc:
            raise GoogleCalendarError(f"Google Calendar request failed: {type(exc).__name__}") from exc

    def exchange_code_for_tokens(
        self, code: str, client_id: str, client_secret: str, redirect_uri: str
    ) -> Dict[str, Any]:
        return self._post_form(
            GOOGLE_TOKEN_URL,
            {
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )

    def refresh_access_token(
        self, refresh_token: str, client_id: str, client_secret: str
    ) -> Dict[str, Any]:
        return self._post_form(
            GOOGLE_TOKEN_URL,
            {
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
                "grant_type": "refresh_token",
            },
        )

    def get_user_email(self, access_token: str) -> Optional[str]:
        try:
            data = self._calendar_request("GET", GOOGLE_USERINFO_URL, access_token=access_token)
            return data.get("email")
        except Exception:
            return None

    def list_calendars(self, access_token: str) -> List[Dict[str, Any]]:
        data = self._calendar_request(
            "GET", f"{GOOGLE_CALENDAR_API_BASE}/users/me/calendarList", access_token=access_token
        )
        items = data.get("items") or []
        return [
            {
                "id": item.get("id", "primary"),
                "summary": item.get("summary", "Primary Calendar"),
                "primary": bool(item.get("primary", False)),
                "timeZone": item.get("timeZone"),
            }
            for item in items
            if isinstance(item, dict)
        ]

    def create_event(
        self,
        access_token: str,
        calendar_id: str,
        event_body: Dict[str, Any],
    ) -> Dict[str, Any]:
        url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{calendar_id}/events"
        return self._calendar_request("POST", url, access_token=access_token, json_payload=event_body)

    def update_event(
        self,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
        event_body: Dict[str, Any],
    ) -> Dict[str, Any]:
        url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{calendar_id}/events/{external_event_id}"
        return self._calendar_request("PATCH", url, access_token=access_token, json_payload=event_body)

    def delete_event(
        self,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
    ) -> Dict[str, Any]:
        url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{calendar_id}/events/{external_event_id}"
        return self._calendar_request("DELETE", url, access_token=access_token)
