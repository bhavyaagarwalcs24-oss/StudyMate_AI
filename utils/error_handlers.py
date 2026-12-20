"""Safe error handling and secret redaction for API & agent calls."""

from __future__ import annotations

import os
import re

from config import get_default_model, get_gemini_api_key


def redact_secrets(message: str) -> str:
    """Scrub any API key strings from error messages before showing or logging."""
    if not message:
        return ""
    sanitized = str(message)
    candidates = {
        get_gemini_api_key() or "",
        os.environ.get("GEMINI_API_KEY", "").strip(),
        os.environ.get("GOOGLE_API_KEY", "").strip(),
    }
    for secret in candidates:
        if len(secret) >= 8:
            sanitized = sanitized.replace(secret, "[REDACTED_API_KEY]")
    # Scrub common Google API key patterns (AIza...)
    sanitized = re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "[REDACTED_API_KEY]", sanitized)
    return sanitized


def classify_api_error(exc: Exception) -> tuple[str, str]:
    """Map an API/ADK exception into (error_code, user_friendly_message)."""
    raw = redact_secrets(str(exc))
    lower = raw.lower()

    if "api key not configured" in lower or "missing api key" in lower or "no api key" in lower:
        return (
            "MISSING_API_KEY",
            "Gemini API key is not configured yet. Add `GEMINI_API_KEY=your_key` to your `.env` file and click **Reload .env** in the sidebar.",
        )

    if any(tok in lower for tok in ("api_key_invalid", "invalid api key", "api key not valid", "401", "unauthenticated")) or (
        "invalid" in lower and "key" in lower and ("api" in lower or "400" in lower)
    ):
        return (
            "INVALID_API_KEY",
            "The configured Gemini API key appears invalid or revoked. Generate a valid key in Google AI Studio, update `GEMINI_API_KEY` in `.env`, and click **Reload .env** in the sidebar.",
        )

    if any(tok in lower for tok in ("403", "permission_denied", "permission denied", "api has not been used", "forbidden")):
        return (
            "PERMISSION_DENIED",
            "This Gemini API key does not have permission for the requested model or the Generative Language API is disabled. Check your key restrictions in Google AI Studio / Google Cloud Console.",
        )

    if any(tok in lower for tok in ("429", "resource_exhausted", "quota", "rate limit", "too many requests")):
        return (
            "RATE_LIMIT",
            f"Gemini API rate limit or quota reached. Please wait a minute and try again, or verify `GEMINI_MODEL` in `.env` (current: `{get_default_model()}`).",
        )

    if any(tok in lower for tok in ("404", "not found", "model not found", "is not supported")):
        return (
            "MODEL_NOT_FOUND",
            f"The configured Gemini model (`{get_default_model()}`) was not found or is unavailable for your key. Check `GEMINI_MODEL` in `.env`. Details: {raw[:220]}",
        )

    if any(tok in lower for tok in ("connection", "timeout", "timed out", "dns", "network", "name or service not known", "ssl", "unreachable", "refused")):
        return (
            "NETWORK_ERROR",
            "Could not reach the Gemini API due to a network or timeout issue. Check your internet connection and click **Reload .env** to retry.",
        )

    if any(tok in lower for tok in ("safety", "blocked", "prohibited")):
        return (
            "SAFETY_BLOCKED",
            "The AI model blocked this request due to content safety filters. Try rephrasing your question.",
        )

    return (
        "API_ERROR",
        f"An error occurred while communicating with Gemini: {raw[:280]}",
    )


class StudyMateAPIError(RuntimeError):
    """Structured exception carrying a safe user-facing message and error code."""

    def __init__(self, code: str, user_message: str) -> None:
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message

    @classmethod
    def from_exception(cls, exc: Exception) -> "StudyMateAPIError":
        if isinstance(exc, cls):
            return exc
        code, message = classify_api_error(exc)
        return cls(code=code, user_message=message)
