"""Reusable Streamlit UI components for StudyMate AI."""

from __future__ import annotations

import html
from typing import Any
import streamlit as st

from config import get_config_fingerprint, get_default_model, is_api_key_configured
from services.gemini_service import GeminiService

_GEMINI_STATUS_KEY = "gemini_health_status"
_SIDEBAR_STATUS_CODES = {
    "MISSING_API_KEY",
    "INVALID_API_KEY",
    "PERMISSION_DENIED",
    "RATE_LIMIT",
    "MODEL_NOT_FOUND",
    "NETWORK_ERROR",
}


def navigate_to(page_name: str) -> None:
    """Switch active sidebar page safely on next rerun."""
    st.session_state["active_page"] = page_name
    st.rerun()


def invalidate_gemini_status_cache() -> None:
    """Clear cached Gemini connectivity status so the next check hits the API."""
    st.session_state.pop(_GEMINI_STATUS_KEY, None)


def get_gemini_status(force_refresh: bool = False) -> dict[str, Any]:
    """Return verified Gemini connectivity status cached per (key, model) fingerprint.

    Never stores or exposes the raw API key. Automatically re-checks when .env
    changes (different fingerprint) or when force_refresh=True.
    """
    active_model = get_default_model()
    fingerprint = get_config_fingerprint()

    if not is_api_key_configured():
        status = {
            "ok": False,
            "code": "MISSING_API_KEY",
            "message": "No Gemini API key configured in environment or `.env`.",
            "model": active_model,
            "fingerprint": fingerprint,
        }
        st.session_state[_GEMINI_STATUS_KEY] = status
        return status

    cached = st.session_state.get(_GEMINI_STATUS_KEY)
    if (
        not force_refresh
        and isinstance(cached, dict)
        and cached.get("fingerprint") == fingerprint
    ):
        return cached

    status = GeminiService().check_connectivity_detailed()
    st.session_state[_GEMINI_STATUS_KEY] = status
    return status


def record_gemini_runtime_error(code: str, message: str) -> None:
    """Synchronize the sidebar status immediately after a live Gemini API error."""
    if code not in _SIDEBAR_STATUS_CODES:
        return
    st.session_state[_GEMINI_STATUS_KEY] = {
        "ok": False,
        "code": code,
        "message": message,
        "model": get_default_model(),
        "fingerprint": get_config_fingerprint(),
    }


def record_gemini_runtime_success() -> None:
    """Synchronize the sidebar status after a successful live Gemini API call."""
    active_model = get_default_model()
    st.session_state[_GEMINI_STATUS_KEY] = {
        "ok": True,
        "code": "OK",
        "message": f"Connected to `{active_model}`.",
        "model": active_model,
        "fingerprint": get_config_fingerprint(),
    }


def render_hero(title: str, subtitle: str, pill: str = "") -> None:
    """Render a styled gradient hero header."""
    pill_html = f'<div class="sm-hero-pill">{html.escape(pill)}</div>' if pill else ""
    st.markdown(
        f"""
        <div class="sm-hero">
            {pill_html}
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "") -> None:
    """Render a clean KPI metric card."""
    sub_html = f'<div class="sm-kpi-sub">{html.escape(subtext)}</div>' if subtext else ""
    st.markdown(
        f"""
        <div class="sm-kpi">
            <div class="sm-kpi-label">{html.escape(label)}</div>
            <div class="sm-kpi-val">{html.escape(value)}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_feature_card(icon: str, title: str, description: str, accent: str = "") -> None:
    """Render a feature highlight card with colored top border."""
    accent_cls = f" {accent}" if accent in ("teal", "amber", "rose") else ""
    st.markdown(
        f"""
        <div class="sm-card{accent_cls}">
            <div class="sm-card-icon">{icon}</div>
            <div class="sm-card-title">{html.escape(title)}</div>
            <div class="sm-card-desc">{html.escape(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_agent_badges(agent_name: str, tools_used: list[str] | None = None) -> None:
    """Render subtle attribution badges showing which ADK agent & tools ran."""
    parts: list[str] = []
    if agent_name:
        pretty = agent_name.replace("_", " ").title()
        parts.append(f'<span class="sm-agent-badge">🤖 ADK Agent: {html.escape(pretty)}</span>')
    for tool in tools_used or []:
        parts.append(f'<span class="sm-tool-badge">🔧 Tool: {html.escape(tool)}</span>')
    if parts:
        st.markdown("".join(parts), unsafe_allow_html=True)


def render_priority_badge(priority: str) -> str:
    """Return HTML pill for a study task priority."""
    p = (priority or "Medium").strip()
    if p == "High":
        return '<span class="sm-prio-high">HIGH</span>'
    if p == "Low":
        return '<span class="sm-prio-low">LOW</span>'
    return '<span class="sm-prio-med">MEDIUM</span>'


def render_api_key_warning() -> bool:
    """Display an actionable banner reflecting ACTUAL Gemini connectivity status.

    Returns True only when live authentication succeeded, False otherwise.
    """
    status = get_gemini_status()
    if status.get("ok"):
        return True

    code = status.get("code", "API_ERROR")
    msg = status.get("message", "Unable to verify Gemini API connection.")

    if code == "MISSING_API_KEY":
        st.warning(
            "**Gemini API key not configured.** To enable live AI tutoring, PDF summarization, "
            "MCQ generation, and AI study tips:\n\n"
            "1. Get a free API key from [Google AI Studio](https://aistudio.google.com/app/apikey).\n"
            "2. Copy `.env.example` to `.env` in the `StudyMate_AI` folder.\n"
            "3. Set `GEMINI_API_KEY=your_actual_key` inside `.env` (never commit `.env` to Git).\n"
            "4. Click **Reload .env** in the sidebar or restart the app.",
            icon="🔑",
        )
    elif code in ("INVALID_API_KEY", "PERMISSION_DENIED"):
        st.error(
            f"**Gemini API Authentication Failed.** {msg}\n\n"
            "Update `GEMINI_API_KEY` in `.env` and click **🔄 Reload .env** in the sidebar.",
            icon="🔐",
        )
    elif code == "RATE_LIMIT":
        st.warning(f"**Gemini API Quota / Rate Limit.** {msg}", icon="⏳")
    else:
        st.error(f"**Gemini API Unavailable.** {msg}", icon="📡")
    return False
