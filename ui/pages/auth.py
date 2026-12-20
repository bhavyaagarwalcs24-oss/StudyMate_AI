"""Modern SaaS Login and Signup authentication views for StudyMate AI."""

from __future__ import annotations

import streamlit as st

from config import CONFIG
from services.auth_service import (
    authenticate_user,
    register_user,
    set_authenticated_session,
)


def _render_brand_panel() -> None:
    """Render the left StudyMate AI branded hero panel."""
    st.markdown(
        f"""
        <div class="sm-auth-brand-panel">
            <div>
                <div class="sm-auth-logo">
                    <span class="sm-auth-logo-mark">🎓</span>
                    <span class="sm-auth-logo-text">{CONFIG.app_name}</span>
                </div>
                <div class="sm-auth-tagline">Learn Smarter with Your Personal AI Tutor.</div>
                <div class="sm-auth-sub">
                    A private, personalized workspace powered by Google Gemini and Agent Development Kit (ADK).
                    Your chats, PDFs, quiz scores, and study schedules stay securely isolated to your account.
                </div>
                <div class="sm-auth-feature">
                    <span>🤖</span>
                    <div><strong>Multi-Agent AI Tutoring</strong><br/>Simple, detailed, or step-by-step explanations for any subject.</div>
                </div>
                <div class="sm-auth-feature">
                    <span>📄</span>
                    <div><strong>PDF Intelligence & Auto-Quizzes</strong><br/>Summarize lecture notes and practice MCQs with instant grading.</div>
                </div>
                <div class="sm-auth-feature">
                    <span>📊</span>
                    <div><strong>Smart Planner & Analytics</strong><br/>Exam-date-aware timetables and personal progress charts.</div>
                </div>
            </div>
            <div class="sm-auth-foot">
                🔒 Protected with bcrypt password hashing &amp; per-account SQLite data isolation.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_auth_page() -> None:
    """Render the Login / Create Account screen for unauthenticated visitors."""
    if "auth_mode" not in st.session_state:
        st.session_state["auth_mode"] = "login"

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    col_brand, col_gap, col_form = st.columns([1.15, 0.08, 1.0])

    with col_brand:
        _render_brand_panel()

    with col_form:
        with st.container(border=True):
            # Persistent flash banners (e.g., after signup or logout)
            if "auth_flash_success" in st.session_state:
                st.success(st.session_state.pop("auth_flash_success"))
            if "auth_flash_info" in st.session_state:
                st.info(st.session_state.pop("auth_flash_info"))

            mode = st.session_state["auth_mode"]

            if mode == "login":
                st.markdown(
                    """
                    <div class="sm-auth-card-header">
                        <div class="sm-auth-card-title">Welcome Back</div>
                        <div class="sm-auth-card-desc">Log in to access your personal StudyMate AI dashboard.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                email = st.text_input(
                    "Email Address",
                    placeholder="student@example.com",
                    key="login_email_input",
                )
                show_login_pwd = st.checkbox("Show password", value=False, key="login_show_pwd")
                password = st.text_input(
                    "Password",
                    type="default" if show_login_pwd else "password",
                    placeholder="Enter your password",
                    key="login_password_input",
                )

                st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
                login_clicked = st.button(
                    "Log In to StudyMate AI",
                    type="primary",
                    use_container_width=True,
                    key="btn_login_submit",
                )

                if login_clicked:
                    ok, msg, user = authenticate_user(email=email, password=password)
                    if ok and user:
                        set_authenticated_session(st.session_state, user)
                        st.session_state.pop("login_password_input", None)
                        st.rerun()
                    else:
                        st.error(msg)

                st.markdown("---")
                st.caption("New to StudyMate AI?")
                if st.button(
                    "✨ Create Account",
                    use_container_width=True,
                    key="btn_switch_to_signup",
                ):
                    st.session_state["auth_mode"] = "signup"
                    st.rerun()

            else:
                st.markdown(
                    """
                    <div class="sm-auth-card-header">
                        <div class="sm-auth-card-title">Create Your Account</div>
                        <div class="sm-auth-card-desc">Sign up to unlock your personal AI tutor and study tracker.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                full_name = st.text_input(
                    "Full Name",
                    placeholder="Enter your full name",
                    key="signup_name_input",
                )
                email = st.text_input(
                    "Email Address",
                    placeholder="student@example.com",
                    key="signup_email_input",
                )
                show_signup_pwd = st.checkbox("Show passwords", value=False, key="signup_show_pwd")
                pwd_type = "default" if show_signup_pwd else "password"
                password = st.text_input(
                    "Password",
                    type=pwd_type,
                    placeholder="Create a strong password",
                    key="signup_password_input",
                )
                confirm_password = st.text_input(
                    "Confirm Password",
                    type=pwd_type,
                    placeholder="Re-enter your password",
                    key="signup_confirm_input",
                )
                st.caption(
                    "Password rules: 8+ characters with uppercase (A-Z), lowercase (a-z), number (0-9), and symbol (!@#$...)."
                )

                st.markdown("<div style='height:0.25rem;'></div>", unsafe_allow_html=True)
                signup_clicked = st.button(
                    "Create My Account",
                    type="primary",
                    use_container_width=True,
                    key="btn_signup_submit",
                )

                if signup_clicked:
                    ok, msg, _user = register_user(
                        full_name=full_name,
                        email=email,
                        password=password,
                        confirm_password=confirm_password,
                    )
                    if ok:
                        st.session_state["auth_flash_success"] = msg
                        st.session_state["auth_mode"] = "login"
                        st.session_state.pop("signup_password_input", None)
                        st.session_state.pop("signup_confirm_input", None)
                        st.rerun()
                    else:
                        st.error(msg)

                st.markdown("---")
                st.caption("Already have an account?")
                if st.button(
                    "← Back to Login",
                    use_container_width=True,
                    key="btn_switch_to_login",
                ):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()
