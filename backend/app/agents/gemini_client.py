import logging
import random
import socket
import time
from typing import Any, Callable, List, Optional, TypeVar

import httpx
from google import genai
from google.genai import errors, types

from app.config import Settings

logger = logging.getLogger(__name__)

FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-3.5-flash")
RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}
T = TypeVar("T")


class GeminiConfigurationError(Exception):
    """Raised when GEMINI_API_KEY is missing or unconfigured."""

    def __init__(self, message: Optional[str] = None):
        super().__init__(
            message
            or (
                "GEMINI_API_KEY is not configured. Copy .env.example to .env "
                "(in the project root or backend/.env), set a valid GEMINI_API_KEY, "
                "and restart the backend server."
            )
        )


class GeminiServiceError(Exception):
    """Raised when an upstream Gemini API request fails."""


def _format_api_error(exc: errors.APIError, model_name: str) -> str:
    code = getattr(exc, "code", None)
    if code in (401, 403):
        return (
            "Gemini API authentication failed (HTTP "
            f"{code}). Verify that GEMINI_API_KEY in .env is valid and active."
        )
    if code == 400:
        return (
            "Gemini API rejected the request (HTTP 400). "
            "Check that GEMINI_API_KEY is valid and the request payload is supported."
        )
    if code == 404:
        return (
            f"Configured Gemini model '{model_name}' was not found or is deprecated (HTTP 404). "
            "Verify GEMINI_MODEL in .env (e.g. gemini-3.5-flash-lite)."
        )
    if code == 429:
        return "Gemini API rate limit or quota exceeded (HTTP 429). Retry shortly."
    if code in (503, 504):
        return f"Gemini model '{model_name}' is temporarily overloaded or timed out (HTTP {code}). Retry shortly."
    return f"Gemini API request failed (HTTP {code or 'unknown'})."


def _format_network_error(exc: Exception) -> str:
    """Return actionable, credential-safe messages for transport-level failures."""
    if isinstance(exc, httpx.ProxyError):
        return (
            "Gemini could not connect through the configured proxy. Verify HTTP_PROXY/"
            "HTTPS_PROXY settings or allow generativelanguage.googleapis.com:443."
        )
    if isinstance(exc, (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout)):
        return (
            "Gemini request timed out. Verify that generativelanguage.googleapis.com:443 "
            "is reachable and retry."
        )
    if isinstance(exc, (httpx.ConnectError, socket.gaierror)):
        return (
            "Gemini connection failed. Check DNS and firewall/proxy access to "
            "generativelanguage.googleapis.com:443."
        )
    return f"Gemini API request failed ({type(exc).__name__})."


class GeminiClientWrapper:
    """Thin, testable wrapper around the official google-genai SDK."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: Optional[genai.Client] = None

    def ensure_configured(self) -> None:
        if not self.settings.is_gemini_configured:
            raise GeminiConfigurationError()

    def _get_client(self) -> genai.Client:
        self.ensure_configured()
        if self._client is None:
            self._client = genai.Client(
                api_key=self.settings.gemini_api_key.strip(),
                http_options=types.HttpOptions(
                    # The SDK uses milliseconds. Do not cut off a valid, slow response
                    # at the former 25 second limit.
                    timeout=self.settings.gemini_timeout_ms,
                    # Retries are handled below so every retry is logged with the model
                    # and operation that triggered it.
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    def _candidate_models(self) -> List[str]:
        primary = self.settings.gemini_model
        models = [primary]
        for fb in FALLBACK_MODELS:
            if fb not in models:
                models.append(fb)
        return models

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        if isinstance(exc, errors.APIError):
            return getattr(exc, "code", None) in RETRYABLE_STATUS_CODES
        return isinstance(
            exc,
            (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
                httpx.WriteTimeout,
                httpx.PoolTimeout,
                httpx.ProxyError,
                socket.gaierror,
            ),
        )

    def _invoke_with_retry(
        self, operation: str, model_name: str, invoke: Callable[[], T]
    ) -> T:
        """Run one idempotent Gemini generation with bounded exponential backoff."""
        max_attempts = self.settings.gemini_max_retries
        last_error: Optional[Exception] = None

        for attempt in range(1, max_attempts + 1):
            started = time.monotonic()
            try:
                response = invoke()
                logger.info(
                    "Gemini %s succeeded: model=%s attempt=%s elapsed_ms=%s",
                    operation,
                    model_name,
                    attempt,
                    round((time.monotonic() - started) * 1000),
                )
                return response
            except Exception as exc:
                last_error = exc
                elapsed_ms = round((time.monotonic() - started) * 1000)
                if not self._is_retryable_error(exc) or attempt >= max_attempts:
                    logger.warning(
                        "Gemini %s failed: model=%s attempt=%s/%s error=%s elapsed_ms=%s",
                        operation,
                        model_name,
                        attempt,
                        max_attempts,
                        type(exc).__name__,
                        elapsed_ms,
                    )
                    raise

                delay_cap = min(
                    self.settings.gemini_retry_max_delay_seconds,
                    self.settings.gemini_retry_initial_delay_seconds * (2 ** (attempt - 1)),
                )
                # Full jitter avoids synchronized retries when several conversations fail together.
                delay = random.uniform(0, delay_cap) if delay_cap else 0
                logger.warning(
                    "Gemini %s retrying: model=%s attempt=%s/%s error=%s elapsed_ms=%s backoff_seconds=%.2f",
                    operation,
                    model_name,
                    attempt,
                    max_attempts,
                    type(exc).__name__,
                    elapsed_ms,
                    delay,
                )
                time.sleep(delay)

        # The loop either returns or raises. This satisfies static type checkers.
        raise RuntimeError("Gemini retry loop exited unexpectedly") from last_error

    def _generate_for_models(
        self, operation: str, invoke: Callable[[str], T]
    ) -> T:
        candidates = self._candidate_models()
        last_error: Optional[Exception] = None

        for index, model_name in enumerate(candidates):
            try:
                return self._invoke_with_retry(
                    operation, model_name, lambda: invoke(model_name)
                )
            except GeminiConfigurationError:
                raise
            except errors.APIError as exc:
                last_error = exc
                code = getattr(exc, "code", None)
                if code in (503, 504) and index < len(candidates) - 1:
                    logger.warning(
                        "Gemini %s switching model after retries: from=%s to=%s status=%s",
                        operation,
                        model_name,
                        candidates[index + 1],
                        code,
                    )
                    continue
                raise GeminiServiceError(_format_api_error(exc, model_name)) from exc
            except Exception as exc:
                last_error = exc
                if self._is_retryable_error(exc) and index < len(candidates) - 1:
                    logger.warning(
                        "Gemini %s switching model after transport retries: from=%s to=%s",
                        operation,
                        model_name,
                        candidates[index + 1],
                    )
                    continue
                raise GeminiServiceError(_format_network_error(exc)) from exc

        if isinstance(last_error, errors.APIError):
            raise GeminiServiceError(_format_api_error(last_error, candidates[-1])) from last_error
        raise GeminiServiceError(_format_network_error(last_error or RuntimeError()))

    def generate_with_tools(
        self,
        contents: List[types.Content],
        system_instruction: str,
        tools: List[types.Tool],
    ) -> Any:
        """Invoke Gemini with function-calling tools enabled."""
        client = self._get_client()
        return self._generate_for_models(
            "tool generation",
            lambda model_name: client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        tools=tools,
                        temperature=0.3,
                    ),
                ),
        )

    def generate_structured(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: Any,
    ) -> str:
        """Invoke Gemini with JSON schema enforcement for structured outputs."""
        client = self._get_client()
        response = self._generate_for_models(
            "structured generation",
            lambda model_name: client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=response_schema,
                        temperature=0.1,
                    ),
                ),
        )
        return response.text or ""
