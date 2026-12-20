"""Secure user authentication, bcrypt password hashing, and session management."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, MutableMapping

import bcrypt

from database.db import db_session, init_db
from utils.validators import sanitize_text

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

# All session_state keys that hold user-specific or sensitive runtime state
USER_SESSION_KEYS = (
    "authenticated",
    "auth_user",
    "active_page",
    "active_chat_session_id",
    "selected_pdf_id",
    "active_quiz_id",
    "last_quiz_result",
    "quiz_start_ts",
    "quiz_loaded_notice",
    "planner_subjects",
    "profile_saved_notice",
    "chat_session_picker",
    "chat_attached_pdf",
    "pdf_library_picker",
    "perf_subject_filter",
)


def normalize_email(email: str | None) -> str:
    """Return lowercased, trimmed email address."""
    return (email or "").strip().lower()


def validate_email(email: str | None) -> tuple[bool, str]:
    """Validate email address format."""
    cleaned = normalize_email(email)
    if not cleaned:
        return False, "Email address is required."
    if len(cleaned) > 254 or not EMAIL_REGEX.match(cleaned):
        return False, "Please enter a valid email address (e.g., student@example.com)."
    return True, ""


def validate_full_name(full_name: str | None) -> tuple[bool, str]:
    """Validate student full name."""
    cleaned = sanitize_text(full_name, 100)
    if not cleaned:
        return False, "Full name is required."
    if len(cleaned) < 2:
        return False, "Full name must be at least 2 characters long."
    return True, ""


def validate_password_strength(password: str | None) -> tuple[bool, str]:
    """Enforce reasonable password security rules."""
    pwd = password or ""
    if not pwd:
        return False, "Password is required."
    if len(pwd) < 8:
        return False, "Password must be at least 8 characters long."
    if len(pwd.encode("utf-8")) > 72:
        return False, "Password must be 72 characters or fewer."
    if not re.search(r"[A-Z]", pwd):
        return False, "Password must include at least one uppercase letter (A-Z)."
    if not re.search(r"[a-z]", pwd):
        return False, "Password must include at least one lowercase letter (a-z)."
    if not re.search(r"\d", pwd):
        return False, "Password must include at least one number (0-9)."
    if not re.search(r"[^A-Za-z0-9]", pwd):
        return False, "Password must include at least one special character (e.g., !@#$%^&*)."
    return True, ""


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt and a fresh random salt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Securely verify a plain-text password against a stored bcrypt hash."""
    if not password or not password_hash:
        return False
    try:
        pwd_bytes = password.encode("utf-8")
        if len(pwd_bytes) > 72:
            return False
        return bcrypt.checkpw(pwd_bytes, password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _public_user_dict(user_row: sqlite3.Row, student_id: int) -> dict[str, Any]:
    """Return safe user metadata WITHOUT password_hash."""
    return {
        "user_id": int(user_row["user_id"]),
        "student_id": int(student_id),
        "full_name": str(user_row["full_name"]),
        "email": str(user_row["email"]),
        "created_at": str(user_row["created_at"]),
    }


def register_user(
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
    db_path: Path | str | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate inputs and register a new student account securely in SQLite."""
    init_db(db_path)

    ok_name, msg_name = validate_full_name(full_name)
    if not ok_name:
        return False, msg_name, None

    ok_email, msg_email = validate_email(email)
    if not ok_email:
        return False, msg_email, None

    ok_pwd, msg_pwd = validate_password_strength(password)
    if not ok_pwd:
        return False, msg_pwd, None

    if password != (confirm_password or ""):
        return False, "Passwords do not match. Please re-enter both passwords.", None

    clean_name = sanitize_text(full_name, 100)
    clean_email = normalize_email(email)
    pw_hash = hash_password(password)

    try:
        with db_session(db_path) as conn:
            existing = conn.execute(
                "SELECT user_id FROM users WHERE LOWER(email) = LOWER(?)",
                (clean_email,),
            ).fetchone()
            if existing:
                return False, "An account with this email already exists. Please log in instead.", None

            cur = conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash)
                VALUES (?, ?, ?)
                """,
                (clean_name, clean_email, pw_hash),
            )
            user_id = int(cur.lastrowid)

            # Create dedicated isolated student profile linked to this user
            st_cur = conn.execute(
                """
                INSERT INTO students (user_id, name, grade_level, primary_goal, daily_study_hours)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, clean_name, "Undergraduate", "Ace upcoming exams", 3.0),
            )
            student_id = int(st_cur.lastrowid)

            row = conn.execute(
                "SELECT user_id, full_name, email, created_at FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return True, "Account created successfully! Please log in with your credentials.", _public_user_dict(row, student_id)
    except sqlite3.IntegrityError:
        return False, "An account with this email already exists. Please log in instead.", None


def authenticate_user(
    email: str,
    password: str,
    db_path: Path | str | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Authenticate an existing student by email and password."""
    init_db(db_path)

    clean_email = normalize_email(email)
    if not clean_email or not password:
        return False, "Please enter both your email address and password.", None

    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT user_id, full_name, email, password_hash, created_at FROM users WHERE LOWER(email) = LOWER(?)",
            (clean_email,),
        ).fetchone()

        if not row or not verify_password(password, row["password_hash"]):
            return False, "Invalid email address or password.", None

        user_id = int(row["user_id"])
        student_row = conn.execute(
            "SELECT id FROM students WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not student_row:
            st_cur = conn.execute(
                """
                INSERT INTO students (user_id, name, grade_level, primary_goal, daily_study_hours)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, str(row["full_name"]), "Undergraduate", "Ace upcoming exams", 3.0),
            )
            student_id = int(st_cur.lastrowid)
        else:
            student_id = int(student_row["id"])

        return True, f"Welcome back, {row['full_name']}!", _public_user_dict(row, student_id)


def get_user_by_id(user_id: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    """Fetch public user profile (never includes password_hash)."""
    init_db(db_path)
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT user_id, full_name, email, created_at FROM users WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
        if not row:
            return None
        student_row = conn.execute(
            "SELECT id FROM students WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
        if not student_row:
            return None
        return _public_user_dict(row, int(student_row["id"]))


def is_authenticated(session_state: MutableMapping[str, Any]) -> bool:
    """Return True strictly when a valid authenticated user session is present."""
    if not session_state.get("authenticated"):
        return False
    user = session_state.get("auth_user")
    return (
        isinstance(user, dict)
        and isinstance(user.get("user_id"), int)
        and isinstance(user.get("student_id"), int)
    )


def set_authenticated_session(session_state: MutableMapping[str, Any], user: dict[str, Any]) -> None:
    """Establish a clean authenticated session for the given user."""
    clear_authenticated_session(session_state)
    session_state["authenticated"] = True
    session_state["auth_user"] = {
        "user_id": int(user["user_id"]),
        "student_id": int(user["student_id"]),
        "full_name": str(user["full_name"]),
        "email": str(user["email"]),
        "created_at": str(user.get("created_at", "")),
    }
    session_state["active_page"] = "Dashboard"


def clear_authenticated_session(session_state: MutableMapping[str, Any]) -> None:
    """Clear authentication state and all user-scoped session values on logout."""
    for key in USER_SESSION_KEYS:
        session_state.pop(key, None)
    # Also remove any dynamic quiz radio or task checkbox keys
    dynamic_prefixes = ("q_", "chk_task_", "del_task_", "del_plan_", "open_quiz_", "ps_")
    for key in list(session_state.keys()):
        if isinstance(key, str) and key.startswith(dynamic_prefixes):
            session_state.pop(key, None)
