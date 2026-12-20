"""Input validation, sanitization, and structured JSON parsing utilities."""

from __future__ import annotations

import json
import re
from typing import Any


def sanitize_text(value: str | None, max_length: int = 10000) -> str:
    """Strip surrounding whitespace, remove null bytes, and cap length."""
    if not value:
        return ""
    cleaned = str(value).replace("\x00", "").strip()
    if len(cleaned) > max_length:
        return cleaned[:max_length]
    return cleaned


def truncate_for_prompt(text: str, max_chars: int = 30000) -> tuple[str, bool]:
    """Truncate long document text for LLM context, returning (text, was_truncated)."""
    cleaned = sanitize_text(text, max_length=max(max_chars * 2, 100000))
    if len(cleaned) <= max_chars:
        return cleaned, False
    cutoff = cleaned.rfind("\n", 0, max_chars)
    if cutoff < int(max_chars * 0.7):
        cutoff = max_chars
    return cleaned[:cutoff].strip(), True


def extract_json_payload(raw_text: str) -> Any:
    """Extract and parse a JSON object or array from an LLM response.

    Handles markdown code fences (```json ... ```) and surrounding prose.
    Raises ValueError if no valid JSON payload can be parsed.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("Model returned an empty response.")

    text = raw_text.strip()

    # 1. Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. Markdown fenced code block
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence_match:
        fenced = fence_match.group(1).strip()
        try:
            return json.loads(fenced)
        except json.JSONDecodeError:
            pass

    # 3. Outer brace/bracket extraction
    first_obj = text.find("{")
    last_obj = text.rfind("}")
    if first_obj != -1 and last_obj > first_obj:
        try:
            return json.loads(text[first_obj : last_obj + 1])
        except json.JSONDecodeError:
            pass

    first_arr = text.find("[")
    last_arr = text.rfind("]")
    if first_arr != -1 and last_arr > first_arr:
        try:
            return json.loads(text[first_arr : last_arr + 1])
        except json.JSONDecodeError:
            pass

    raise ValueError("Could not parse valid JSON from the AI response.")


def safe_filename(filename: str) -> str:
    """Return a clean display filename without directory traversal characters."""
    name = (filename or "document.pdf").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w.\- ()]", "_", name).strip()
    return name or "document.pdf"
