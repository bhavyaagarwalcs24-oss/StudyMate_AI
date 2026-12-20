"""Main Streamlit entry point for StudyMate AI — AI-Powered Personal Learning Assistant."""

from __future__ import annotations

import html
import streamlit as st

from config import CONFIG, get_default_model, reload_env
from database.db import init_db
from database.repositories import StudentRepository
from services.auth_service import (
    clear_authenticated_session,
    is_authenticated,
)
from ui.components import get_gemini_status
from ui.pages.about import render_about
from ui.pages.ai_chat import render_ai_chat
from ui.pages.auth import render_auth_page
from ui.pages.dashboard import render_dashboard
from ui.pages.mcq_generator import render_mcq_generator
from ui.pages.pdf_summarizer import render_pdf_summarizer
from ui.pages.performance_tracker import render_performance_tracker
from ui.pages.study_planner import render_study_planner
from ui.styles import CUSTOM_CSS

PAGES = [
    "Dashboard",
    "AI Study Chat",
    "PDF Summarizer",
    "MCQ Generator",
    "Study Planner",
    "Performance Tracker",
    "About Project",
]

PAGE_LABELS = {
    "Dashboard": "🏠 Dashboard",
    "AI Study Chat": "💬 AI Study Chat",
    "PDF Summarizer": "📄 PDF Summarizer",
    "MCQ Generator": "📝 MCQ Generator",
    "Study Planner": "📅 Study Planner",
    "Performance Tracker": "📊 Performance Tracker",
    "About Project": "ℹ️ About Project",
}


def main() -> None:
    st.set_page_config(
        page_title=f"{CONFIG.app_name} — {CONFIG.app_tagline}",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded" if is_authenticated(st.session_state) else "collapsed",
    )
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    # Ensure SQLite schema and safe migrations are applied
    init_db()

    # Authentication gate: prevent unauthenticated access to dashboard & features
    if not is_authenticated(st.session_state):
        render_auth_page()
        return

    auth_user = st.session_state["auth_user"]
    user_id = int(auth_user["user_id"])
    student_repo = StudentRepository()
    student = student_repo.get_student_by_user_id(user_id)

    if not student:
        # Session points to missing/deleted user — force safe logout
        clear_authenticated_session(st.session_state)
        st.session_state["auth_flash_info"] = "Your session expired. Please log in again."
        st.rerun()
        return

    if "active_page" not in st.session_state or st.session_state["active_page"] not in PAGES:
        st.session_state["active_page"] = "Dashboard"

    # Sidebar Navigation & Authenticated User Controls
    with st.sidebar:
        st.markdown(
            f"""
            <div class="sm-brand">
                <div class="sm-brand-title">🎓 {CONFIG.app_name}</div>
                <div class="sm-brand-sub">{CONFIG.app_tagline}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Authenticated user chip
        safe_name = html.escape(str(student.get("name", auth_user.get("full_name", "Student"))))
        safe_email = html.escape(str(student.get("email", auth_user.get("email", ""))))
        st.markdown(
            f"""
            <div class="sm-user-chip">
                <div class="sm-user-name">👋 {safe_name}</div>
                <div class="sm-user-email">{safe_email}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        selected = st.radio(
            "Navigation",
            options=PAGES,
            index=PAGES.index(st.session_state["active_page"]),
            format_func=lambda p: PAGE_LABELS[p],
            label_visibility="visible",
        )
        if selected != st.session_state["active_page"]:
            st.session_state["active_page"] = selected
            st.rerun()

        st.markdown("---")

        # Real verified Gemini API status (NEVER displays key value)
        api_status = get_gemini_status()
        status_model = html.escape(str(api_status.get("model", get_default_model())))
        if api_status.get("ok"):
            st.markdown(
                f'<div class="sm-status-ok">🟢 Gemini API: Connected<br/><span style="font-weight:400;font-size:0.72rem;">Model: {status_model}</span></div>',
                unsafe_allow_html=True,
            )
        else:
            code = api_status.get("code", "API_ERROR")
            if code == "MISSING_API_KEY":
                cls, label, hint = "sm-status-warn", "🟡 Gemini API: Key Missing", "Add GEMINI_API_KEY in .env"
            elif code in ("INVALID_API_KEY", "PERMISSION_DENIED"):
                cls, label, hint = "sm-status-err", "🔴 Gemini API: Invalid Key", "Check GEMINI_API_KEY in .env"
            elif code == "RATE_LIMIT":
                cls, label, hint = "sm-status-warn", "🟡 Gemini API: Quota Limit", "Retry after a short wait"
            elif code == "MODEL_NOT_FOUND":
                cls, label, hint = "sm-status-warn", "🟡 Gemini API: Model Error", f"Check {status_model}"
            elif code == "NETWORK_ERROR":
                cls, label, hint = "sm-status-err", "🔴 Gemini API: Unreachable", "Check internet connection"
            else:
                cls, label, hint = "sm-status-err", "🔴 Gemini API: Error", "Open About Project for details"
            st.markdown(
                f'<div class="{cls}">{label}<br/><span style="font-weight:400;font-size:0.72rem;">{hint}</span></div>',
                unsafe_allow_html=True,
            )

        if st.button("🔄 Reload .env", use_container_width=True, key="sidebar_reload_env"):
            found = reload_env()
            if not found:
                get_gemini_status(force_refresh=True)
                st.session_state["reload_env_notice"] = ("warning", "No valid API key found in .env.")
            else:
                checked = get_gemini_status(force_refresh=True)
                if checked.get("ok"):
                    st.session_state["reload_env_notice"] = ("success", checked["message"])
                elif checked.get("code") == "RATE_LIMIT":
                    st.session_state["reload_env_notice"] = ("warning", checked["message"])
                else:
                    st.session_state["reload_env_notice"] = ("error", checked["message"])
            st.rerun()

        if "reload_env_notice" in st.session_state:
            level, msg = st.session_state.pop("reload_env_notice")
            if level == "success":
                st.success(msg)
            elif level == "warning":
                st.warning(msg)
            else:
                st.error(msg)

        st.markdown("---")

        # Student Profile Editor (scoped to authenticated user)
        with st.expander("👤 Student Profile", expanded=False):
            with st.form("student_profile_form"):
                p_name = st.text_input("Name", value=student.get("name", "Student"))
                grade_options = ["High School", "Undergraduate", "Postgraduate", "Self-Learner", "Exam Prep"]
                cur_grade = student.get("grade_level", "Undergraduate")
                grade_idx = grade_options.index(cur_grade) if cur_grade in grade_options else 1
                p_grade = st.selectbox("Level", grade_options, index=grade_idx)
                p_goal = st.text_input("Primary Goal", value=student.get("primary_goal", "Ace upcoming exams"))
                safe_hours = max(0.5, min(14.0, float(student.get("daily_study_hours", 3.0))))
                p_hours = st.number_input(
                    "Daily Hours",
                    min_value=0.5,
                    max_value=14.0,
                    value=safe_hours,
                    step=0.5,
                )
                if st.form_submit_button("Save Profile", use_container_width=True):
                    student = student_repo.update_student(
                        student_id=int(student["id"]),
                        user_id=user_id,
                        name=p_name,
                        grade_level=p_grade,
                        primary_goal=p_goal,
                        daily_study_hours=float(p_hours),
                    )
                    st.session_state["auth_user"]["full_name"] = student["name"]
                    st.session_state["profile_saved_notice"] = "Profile updated!"
                    st.rerun()
            if "profile_saved_notice" in st.session_state:
                st.success(st.session_state.pop("profile_saved_notice"))

        if st.button("🚪 Logout", use_container_width=True, key="sidebar_logout_btn"):
            clear_authenticated_session(st.session_state)
            st.session_state["auth_mode"] = "login"
            st.session_state["auth_flash_info"] = "You have been logged out safely."
            st.rerun()

        st.caption(f"StudyMate AI v{CONFIG.app_version} • SQLite Local DB")

    # Route to selected page (authenticated student only)
    active = st.session_state["active_page"]
    if active == "Dashboard":
        render_dashboard(student)
    elif active == "AI Study Chat":
        render_ai_chat(student)
    elif active == "PDF Summarizer":
        render_pdf_summarizer(student)
    elif active == "MCQ Generator":
        render_mcq_generator(student)
    elif active == "Study Planner":
        render_study_planner(student)
    elif active == "Performance Tracker":
        render_performance_tracker(student)
    elif active == "About Project":
        render_about()


if __name__ == "__main__":
    main()
