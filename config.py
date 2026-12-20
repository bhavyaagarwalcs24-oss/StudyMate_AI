"""Central configuration and environment management for StudyMate AI."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
ENV_PATH = BASE_DIR / ".env"

_PLACEHOLDER_KEYS = {
    "your_gemini_api_key_here",
    "your_real_api_key_here",
    "your_actual_gemini_api_key_here",
    "your_actual_key",
    "your_api_key_here",
    "replace_me",
    "changeme",
}

# Load .env file if present without overriding explicitly exported env vars
load_dotenv(dotenv_path=ENV_PATH, override=False)

# Ensure runtime directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def _clean_secret(raw: str | None) -> str | None:
    """Trim whitespace and surrounding quotes, rejecting empty/placeholder values."""
    if not raw:
        return None
    cleaned = str(raw).strip()
    if len(cleaned) >= 2 and cleaned[0] in ("'", '"') and cleaned[-1] == cleaned[0]:
        cleaned = cleaned[1:-1].strip()
    if not cleaned or cleaned.lower() in _PLACEHOLDER_KEYS:
        return None
    return cleaned


def get_gemini_api_key() -> str | None:
    """Return configured Gemini API key from environment variables.

    Checks GEMINI_API_KEY first (documented in .env.example), then GOOGLE_API_KEY.
    Never logs or returns placeholder template values.
    """
    gemini_val = _clean_secret(os.environ.get("GEMINI_API_KEY"))
    if gemini_val:
        return gemini_val
    return _clean_secret(os.environ.get("GOOGLE_API_KEY"))


def is_api_key_configured() -> bool:
    """Return True when a non-placeholder Gemini API key is available."""
    return get_gemini_api_key() is not None


def sync_api_key_env() -> None:
    """Ensure google-adk and google-genai always resolve the SAME active API key.

    When GEMINI_API_KEY is set, removes any conflicting/stale GOOGLE_API_KEY so
    google-genai (and ADK's Gemini model) never silently prefers an outdated key.
    """
    gemini_val = _clean_secret(os.environ.get("GEMINI_API_KEY"))
    google_val = _clean_secret(os.environ.get("GOOGLE_API_KEY"))

    if gemini_val:
        os.environ["GEMINI_API_KEY"] = gemini_val
        # Avoid stale GOOGLE_API_KEY overriding GEMINI_API_KEY inside google-genai
        if google_val and google_val != gemini_val:
            os.environ.pop("GOOGLE_API_KEY", None)
        elif google_val == gemini_val:
            os.environ.pop("GOOGLE_API_KEY", None)
    elif google_val:
        os.environ["GOOGLE_API_KEY"] = google_val


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def get_default_model() -> str:
    """Return the active Gemini model name from environment variables."""
    raw = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    cleaned = raw.strip().strip('"').strip("'")
    return cleaned or DEFAULT_GEMINI_MODEL


def get_config_fingerprint() -> str:
    """Return a non-reversible SHA-256 fingerprint of the active key and model."""
    key = get_gemini_api_key() or ""
    model = get_default_model()
    digest = hashlib.sha256(f"{key}|{model}".encode("utf-8")).hexdigest()
    return digest[:16]


def reload_env() -> bool:
    """Reload .env from disk, clearing stale cached key/model values.

    Returns True when a non-placeholder API key is available after reload.
    """
    file_values = dotenv_values(dotenv_path=ENV_PATH) if ENV_PATH.exists() else {}

    # Refresh GEMINI_API_KEY and GOOGLE_API_KEY strictly from .env when defined
    if "GEMINI_API_KEY" in file_values:
        val = _clean_secret(file_values.get("GEMINI_API_KEY"))
        if val:
            os.environ["GEMINI_API_KEY"] = val
        else:
            os.environ.pop("GEMINI_API_KEY", None)
        # Drop stale GOOGLE_API_KEY unless .env explicitly provides it too
        if "GOOGLE_API_KEY" not in file_values:
            os.environ.pop("GOOGLE_API_KEY", None)

    if "GOOGLE_API_KEY" in file_values:
        val = _clean_secret(file_values.get("GOOGLE_API_KEY"))
        if val:
            os.environ["GOOGLE_API_KEY"] = val
        else:
            os.environ.pop("GOOGLE_API_KEY", None)

    if "GEMINI_MODEL" in file_values:
        model_val = (file_values.get("GEMINI_MODEL") or "").strip()
        if model_val:
            os.environ["GEMINI_MODEL"] = model_val
        else:
            os.environ.pop("GEMINI_MODEL", None)

    # Apply any remaining keys from .env (MAX_PDF_SIZE_MB, MAX_CONTEXT_CHARS, etc.)
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    sync_api_key_env()
    return is_api_key_configured()


@dataclass(frozen=True)
class AppConfig:
    """Immutable application settings."""

    app_name: str = "StudyMate AI"
    app_tagline: str = "AI-Powered Personal Learning Assistant"
    app_version: str = "1.0.0"
    db_path: Path = Path(os.environ.get("STUDYMATE_DB_PATH", str(DATA_DIR / "studymate.db")))
    default_model: str = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    max_pdf_size_mb: int = int(os.environ.get("MAX_PDF_SIZE_MB", "15"))
    max_context_chars: int = int(os.environ.get("MAX_CONTEXT_CHARS", "30000"))
    adk_app_name: str = "studymate_ai_app"


CONFIG = AppConfig()

COMMON_SUBJECTS = [
    "General",
    "Mathematics",
    "Physics",
    "Chemistry",
    "Biology",
    "Computer Science",
    "Data Structures & Algorithms",
    "Artificial Intelligence",
    "History",
    "Geography",
    "Economics",
    "Literature & English",
    "Business Studies",
    "Other",
]

EXPLANATION_MODES = {
    "Simple & Clear": "Explain in very simple, beginner-friendly English with relatable everyday examples.",
    "Short Summary": "Give a concise, high-yield answer in 3-6 crisp bullet points or a short paragraph.",
    "Detailed Explanation": "Provide a thorough, well-structured explanation with headings, key concepts, examples, and a quick takeaway.",
    "Step-by-Step Solution": "Solve or explain strictly step by step, numbering each step clearly and stating the reason behind each step.",
}

sync_api_key_env()
