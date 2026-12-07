import hashlib
import hmac
import re
from typing import Any, Dict, List, Optional

import httpx

GRAPH_API_BASE = "https://graph.facebook.com/v20.0"


class WhatsAppProviderError(Exception):
    """Raised when Meta WhatsApp Cloud API rejects a request or is unreachable."""


def normalize_phone_e164(phone: Optional[str]) -> str:
    """Normalize phone number digits for Meta Graph API and inbound matching."""
    if not phone:
        return ""
    digits = re.sub(r"[^\d]", "", str(phone))
    if len(digits) == 10:
        # Default to +91 (India) if 10-digit mobile provided without country code
        digits = f"91{digits}"
    return digits


class WhatsAppCloudProvider:
    """Official Meta WhatsApp Business Cloud API v20.0 provider adapter."""

    def __init__(self, http_client: Optional[httpx.Client] = None):
        self._http_client = http_client

    def _request(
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

            data = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                err_msg = (
                    data.get("error", {}).get("message")
                    if isinstance(data, dict)
                    else None
                ) or f"WhatsApp Cloud API error (HTTP {resp.status_code})"
                raise WhatsAppProviderError(err_msg)
            return data if isinstance(data, dict) else {}
        except WhatsAppProviderError:
            raise
        except Exception as exc:
            raise WhatsAppProviderError(f"WhatsApp API request failed: {type(exc).__name__}") from exc

    def test_connection(self, phone_number_id: str, access_token: str) -> Dict[str, Any]:
        """Verify Phone Number ID and access token directly against Meta Graph API."""
        url = f"{GRAPH_API_BASE}/{phone_number_id}?fields=display_phone_number,verified_name,quality_rating"
        return self._request("GET", url, access_token=access_token)

    def send_text_message(
        self,
        phone_number_id: str,
        access_token: str,
        to_phone: str,
        text: str,
    ) -> Dict[str, Any]:
        """Send a session text message (requires active 24h customer-initiated window)."""
        normalized = normalize_phone_e164(to_phone)
        if not normalized:
            raise WhatsAppProviderError("Invalid recipient phone number.")
        url = f"{GRAPH_API_BASE}/{phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": normalized,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        return self._request("POST", url, access_token=access_token, json_payload=payload)

    def send_template_message(
        self,
        phone_number_id: str,
        access_token: str,
        to_phone: str,
        template_name: str,
        language_code: str = "en",
        body_params: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Send a Meta-approved WhatsApp template message (valid outside 24h window)."""
        normalized = normalize_phone_e164(to_phone)
        if not normalized:
            raise WhatsAppProviderError("Invalid recipient phone number.")
        url = f"{GRAPH_API_BASE}/{phone_number_id}/messages"
        components = []
        if body_params:
            components.append(
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(p)} for p in body_params],
                }
            )
        payload: Dict[str, Any] = {
            "messaging_product": "whatsapp",
            "to": normalized,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code or "en"},
            },
        }
        if components:
            payload["template"]["components"] = components
        return self._request("POST", url, access_token=access_token, json_payload=payload)

    @staticmethod
    def verify_webhook_signature(
        raw_body: bytes, signature_header: Optional[str], app_secret: str
    ) -> bool:
        """Verify Meta X-Hub-Signature-256 HMAC header against app secret."""
        if not signature_header or not app_secret:
            return False
        if not signature_header.startswith("sha256="):
            return False
        provided_hex = signature_header.split("sha256=", 1)[1].strip()
        expected_hex = hmac.new(
            app_secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(provided_hex, expected_hex)
