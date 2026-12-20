"""Direct Google Gemini API service for structured educational tasks & health checks."""

from __future__ import annotations

from typing import Any

from google import genai
from google.genai import types

from config import (
    CONFIG,
    get_config_fingerprint,
    get_default_model,
    get_gemini_api_key,
    sync_api_key_env,
)
from utils.error_handlers import StudyMateAPIError, classify_api_error
from utils.validators import extract_json_payload, truncate_for_prompt


class GeminiService:
    """Thin, safe wrapper around the official google-genai SDK.

    Resolves both the active API key and default model dynamically on each call
    so Reload .env always takes effect without stale cached credentials.
    """

    def __init__(self, model: str | None = None) -> None:
        self._explicit_model = model.strip() if model else None

    @property
    def model(self) -> str:
        return self._explicit_model or get_default_model()

    def _get_client(self) -> genai.Client:
        sync_api_key_env()
        api_key = get_gemini_api_key()
        if not api_key:
            raise StudyMateAPIError(
                "MISSING_API_KEY",
                "Gemini API key is not configured yet. Add `GEMINI_API_KEY=your_key` to your `.env` file and click **Reload .env** in the sidebar.",
            )
        return genai.Client(api_key=api_key)

    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.4,
        json_mode: bool = False,
    ) -> str:
        """Generate text from Gemini with safe error handling."""
        try:
            client = self._get_client()
            cfg_kwargs: dict[str, Any] = {"temperature": temperature}
            if system_instruction:
                cfg_kwargs["system_instruction"] = system_instruction
            if json_mode:
                cfg_kwargs["response_mime_type"] = "application/json"

            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(**cfg_kwargs),
            )
            text = (response.text or "").strip()
            if not text:
                raise StudyMateAPIError(
                    "EMPTY_RESPONSE",
                    "Gemini returned an empty response. Please try rephrasing your prompt.",
                )
            return text
        except StudyMateAPIError:
            raise
        except Exception as exc:
            code, msg = classify_api_error(exc)
            raise StudyMateAPIError(code, msg) from exc

    def check_connectivity_detailed(self) -> dict[str, Any]:
        """Verify live Gemini API authentication and connectivity without exposing the key."""
        sync_api_key_env()
        active_model = self.model
        fingerprint = get_config_fingerprint()
        if not get_gemini_api_key():
            return {
                "ok": False,
                "code": "MISSING_API_KEY",
                "message": "No Gemini API key configured in environment or `.env`.",
                "model": active_model,
                "fingerprint": fingerprint,
            }
        try:
            reply = self.generate_text(
                prompt="Reply with the single word: READY",
                temperature=0.0,
            )
            return {
                "ok": True,
                "code": "OK",
                "message": f"Connected to `{active_model}` (response: {reply[:40]}).",
                "model": active_model,
                "fingerprint": fingerprint,
            }
        except StudyMateAPIError as exc:
            return {
                "ok": False,
                "code": exc.code,
                "message": exc.user_message,
                "model": active_model,
                "fingerprint": fingerprint,
            }

    def check_connectivity(self) -> tuple[bool, str]:
        """Verify live Gemini API connectivity without exposing the key."""
        status = self.check_connectivity_detailed()
        return bool(status["ok"]), str(status["message"])

    def summarize_document(
        self,
        document_text: str,
        filename: str = "document.pdf",
        subject: str = "General",
    ) -> dict[str, Any]:
        """Generate short summary, detailed summary, key topics, and revision notes."""
        excerpt, truncated = truncate_for_prompt(document_text, CONFIG.max_context_chars)
        truncation_note = (
            "\nNote: The document was very long, so only the first portion is included."
            if truncated
            else ""
        )

        prompt = f"""You are StudyMate AI, an expert academic tutor.
Analyze the following study document titled "{filename}" (Subject: {subject}).{truncation_note}

Return a valid JSON object with EXACTLY these keys:
{{
  "short_summary": "A clear 3-5 sentence overview in simple English.",
  "detailed_summary": "A thorough, well-structured Markdown summary using headings and bullet points so a student understands every key concept.",
  "important_topics": ["Topic 1", "Topic 2", "... 5 to 10 high-yield exam topics"],
  "revision_notes": "Concise exam revision notes in Markdown with definitions, formulas/rules (if any), key takeaways, and quick memory tips."
}}

Document content:
\"\"\"
{excerpt}
\"\"\"
"""
        raw = self.generate_text(
            prompt=prompt,
            system_instruction="Always return strictly valid JSON matching the requested schema. Use clear, simple English suitable for students.",
            temperature=0.3,
            json_mode=True,
        )
        data = extract_json_payload(raw)
        if not isinstance(data, dict):
            raise StudyMateAPIError("PARSE_ERROR", "Gemini did not return a structured summary object. Please retry.")

        topics = data.get("important_topics", [])
        if not isinstance(topics, list):
            topics = [str(topics)]
        topics = [str(t).strip() for t in topics if str(t).strip()]

        return {
            "short_summary": str(data.get("short_summary", "")).strip(),
            "detailed_summary": str(data.get("detailed_summary", "")).strip(),
            "important_topics": topics,
            "revision_notes": str(data.get("revision_notes", "")).strip(),
            "truncated": truncated,
        }

    def generate_study_advice(
        self,
        subjects_summary: str,
        goal: str,
        daily_hours: float,
    ) -> str:
        """Generate practical, personalized exam preparation tips via Gemini."""
        prompt = f"""You are StudyMate AI's academic strategist.
A student has the following upcoming exams/topics:
{subjects_summary}

Goal: {goal}
Available study time per day: {daily_hours} hours.

Give concise, actionable study advice in Markdown (max 200 words) covering:
1. Prioritization strategy
2. Recommended study technique (e.g., Pomodoro, active recall, spaced repetition)
3. Exam-week revision tip
Use encouraging, simple English."""
        return self.generate_text(prompt=prompt, temperature=0.5)
