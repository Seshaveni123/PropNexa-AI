from email.message import EmailMessage
import re
import smtplib
import ssl
from typing import Any, Dict, Optional

import httpx

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmailProviderError(Exception):
    """Raised when an email provider configuration or delivery request fails."""


def validate_email_address(email: Optional[str]) -> bool:
    if not email:
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def test_email_connection(
    provider_type: str,
    config: Dict[str, Any],
    credentials: Dict[str, Any],
    http_client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """Validate SMTP credentials or API key against configured email provider."""
    ptype = (provider_type or "smtp").lower()
    if ptype == "smtp":
        host = config.get("smtp_host")
        port = int(config.get("smtp_port") or 587)
        username = config.get("smtp_username") or config.get("sender_email")
        password = credentials.get("smtp_password")
        use_tls = bool(config.get("use_tls", True))
        if not host or not username or not password:
            raise EmailProviderError("SMTP host, username, and password are required.")
        try:
            if port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=12, context=ssl.create_default_context()) as server:
                    server.login(username, password)
            else:
                with smtplib.SMTP(host, port, timeout=12) as server:
                    if use_tls:
                        server.starttls(context=ssl.create_default_context())
                    server.login(username, password)
            return {"status": "ok", "provider": "smtp", "detail": f"Authenticated to {host}:{port}"}
        except Exception as exc:
            raise EmailProviderError(f"SMTP authentication failed: {exc}") from exc

    if ptype == "sendgrid":
        api_key = credentials.get("api_key")
        if not api_key:
            raise EmailProviderError("SendGrid API key is required.")
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            if http_client is not None:
                resp = http_client.get("https://api.sendgrid.com/v3/user/profile", headers=headers, timeout=12.0)
            else:
                with httpx.Client(timeout=12.0) as client:
                    resp = client.get("https://api.sendgrid.com/v3/user/profile", headers=headers)
            if resp.status_code >= 400:
                raise EmailProviderError(f"SendGrid validation failed (HTTP {resp.status_code})")
            return {"status": "ok", "provider": "sendgrid", "detail": "SendGrid API key verified."}
        except EmailProviderError:
            raise
        except Exception as exc:
            raise EmailProviderError(f"SendGrid connection failed: {type(exc).__name__}") from exc

    if ptype == "resend":
        api_key = credentials.get("api_key")
        if not api_key:
            raise EmailProviderError("Resend API key is required.")
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            if http_client is not None:
                resp = http_client.get("https://api.resend.com/domains", headers=headers, timeout=12.0)
            else:
                with httpx.Client(timeout=12.0) as client:
                    resp = client.get("https://api.resend.com/domains", headers=headers)
            if resp.status_code >= 400:
                raise EmailProviderError(f"Resend validation failed (HTTP {resp.status_code})")
            return {"status": "ok", "provider": "resend", "detail": "Resend API key verified."}
        except EmailProviderError:
            raise
        except Exception as exc:
            raise EmailProviderError(f"Resend connection failed: {type(exc).__name__}") from exc

    raise EmailProviderError(f"Unsupported email provider type: {provider_type}")


def send_email_via_provider(
    provider_type: str,
    config: Dict[str, Any],
    credentials: Dict[str, Any],
    to_email: str,
    subject: str,
    body: str,
    http_client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """
    Dispatch an email via configured SMTP or API adapter.
    Returns initial status ('accepted_by_provider' or 'sent') — never claims 'delivered'
    until confirmed by provider webhook.
    """
    if not validate_email_address(to_email):
        raise EmailProviderError(f"Invalid recipient email address: '{to_email}'")

    sender_email = str(config.get("sender_email") or "").strip()
    sender_name = str(config.get("sender_name") or "PropNexa Real Estate").strip()
    if not validate_email_address(sender_email):
        raise EmailProviderError("Configured sender email address is invalid.")

    ptype = (provider_type or "smtp").lower()

    if ptype == "smtp":
        host = config.get("smtp_host")
        port = int(config.get("smtp_port") or 587)
        username = config.get("smtp_username") or sender_email
        password = credentials.get("smtp_password")
        use_tls = bool(config.get("use_tls", True))
        if not host or not password:
            raise EmailProviderError("Incomplete SMTP configuration or credentials.")

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{sender_name} <{sender_email}>"
        msg["To"] = to_email
        msg.set_content(body)

        try:
            if port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context()) as server:
                    server.login(username, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=15) as server:
                    if use_tls:
                        server.starttls(context=ssl.create_default_context())
                    server.login(username, password)
                    server.send_message(msg)
            return {
                "accepted": True,
                "status": "sent",
                "external_message_id": msg.get("Message-ID"),
            }
        except Exception as exc:
            raise EmailProviderError(f"SMTP send failed: {exc}") from exc

    if ptype == "sendgrid":
        api_key = credentials.get("api_key")
        if not api_key:
            raise EmailProviderError("SendGrid API key missing.")
        payload = {
            "personalizations": [{"to": [{"email": to_email}]}],
            "from": {"email": sender_email, "name": sender_name},
            "subject": subject,
            "content": [{"type": "text/plain", "value": body}],
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            if http_client is not None:
                resp = http_client.post("https://api.sendgrid.com/v3/mail/send", headers=headers, json=payload, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post("https://api.sendgrid.com/v3/mail/send", headers=headers, json=payload)
            if resp.status_code >= 400:
                raise EmailProviderError(f"SendGrid send rejected (HTTP {resp.status_code})")
            return {
                "accepted": True,
                "status": "accepted_by_provider",
                "external_message_id": resp.headers.get("X-Message-Id"),
            }
        except EmailProviderError:
            raise
        except Exception as exc:
            raise EmailProviderError(f"SendGrid send failed: {type(exc).__name__}") from exc

    if ptype == "resend":
        api_key = credentials.get("api_key")
        if not api_key:
            raise EmailProviderError("Resend API key missing.")
        payload = {
            "from": f"{sender_name} <{sender_email}>",
            "to": [to_email],
            "subject": subject,
            "text": body,
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            if http_client is not None:
                resp = http_client.post("https://api.resend.com/emails", headers=headers, json=payload, timeout=15.0)
            else:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post("https://api.resend.com/emails", headers=headers, json=payload)
            data = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                raise EmailProviderError(f"Resend send rejected (HTTP {resp.status_code})")
            return {
                "accepted": True,
                "status": "accepted_by_provider",
                "external_message_id": data.get("id") if isinstance(data, dict) else None,
            }
        except EmailProviderError:
            raise
        except Exception as exc:
            raise EmailProviderError(f"Resend send failed: {type(exc).__name__}") from exc

    raise EmailProviderError(f"Unsupported email provider type: {provider_type}")
