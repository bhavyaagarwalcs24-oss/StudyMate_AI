"""SQLite connection management, schema initialization, and safe migrations."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config import CONFIG

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE,
    name TEXT NOT NULL,
    grade_level TEXT DEFAULT 'Undergraduate',
    primary_goal TEXT DEFAULT 'Exam Preparation',
    daily_study_hours REAL DEFAULT 3.0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    user_id INTEGER,
    title TEXT NOT NULL DEFAULT 'New Study Session',
    subject TEXT NOT NULL DEFAULT 'General',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    agent_name TEXT DEFAULT '',
    tools_used TEXT DEFAULT '[]',
    explanation_mode TEXT DEFAULT 'Simple & Clear',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    user_id INTEGER,
    filename TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    page_count INTEGER NOT NULL DEFAULT 0,
    char_count INTEGER NOT NULL DEFAULT 0,
    extracted_text TEXT NOT NULL DEFAULT '',
    short_summary TEXT DEFAULT '',
    detailed_summary TEXT DEFAULT '',
    important_topics TEXT DEFAULT '[]',
    revision_notes TEXT DEFAULT '',
    subject TEXT NOT NULL DEFAULT 'General',
    status TEXT NOT NULL DEFAULT 'extracted',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    user_id INTEGER,
    title TEXT NOT NULL,
    subject TEXT NOT NULL DEFAULT 'General',
    source_type TEXT NOT NULL CHECK(source_type IN ('topic', 'pdf')),
    source_ref TEXT NOT NULL,
    difficulty TEXT NOT NULL DEFAULT 'Medium',
    num_questions INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    question_index INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    options_json TEXT NOT NULL,
    correct_option_index INTEGER NOT NULL CHECK(correct_option_index BETWEEN 0 AND 3),
    explanation TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    user_id INTEGER,
    subject TEXT NOT NULL DEFAULT 'General',
    difficulty TEXT NOT NULL DEFAULT 'Medium',
    score INTEGER NOT NULL,
    total_questions INTEGER NOT NULL,
    percentage REAL NOT NULL,
    answers_json TEXT NOT NULL,
    time_taken_seconds INTEGER DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS study_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    user_id INTEGER,
    title TEXT NOT NULL,
    goal TEXT NOT NULL DEFAULT '',
    daily_hours REAL NOT NULL DEFAULT 3.0,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    ai_advice TEXT DEFAULT '',
    ai_generated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS study_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER,
    student_id INTEGER NOT NULL,
    user_id INTEGER,
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    exam_date TEXT DEFAULT '',
    scheduled_date TEXT NOT NULL,
    duration_hours REAL NOT NULL DEFAULT 1.0,
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('Low', 'Medium', 'High')),
    notes TEXT DEFAULT '',
    is_completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (plan_id) REFERENCES study_plans(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_documents_student ON documents(student_id);
CREATE INDEX IF NOT EXISTS idx_quiz_attempts_student ON quiz_attempts(student_id);
CREATE INDEX IF NOT EXISTS idx_quiz_attempts_subject ON quiz_attempts(subject);
CREATE INDEX IF NOT EXISTS idx_study_tasks_student_date ON study_tasks(student_id, scheduled_date);
"""


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {str(r["name"]) for r in rows}


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Safely upgrade existing pre-auth databases without losing any existing rows."""
    # Ensure user_id column exists on students and all per-user data tables
    tables_needing_user_id = (
        "students",
        "chat_sessions",
        "documents",
        "quizzes",
        "quiz_attempts",
        "study_plans",
        "study_tasks",
    )
    for tbl in tables_needing_user_id:
        cols = _table_columns(conn, tbl)
        if "user_id" not in cols:
            conn.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id INTEGER")

    # Create user_id indexes AFTER columns are guaranteed to exist
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_students_user_id ON students(user_id) WHERE user_id IS NOT NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_sessions_user ON chat_sessions(user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_quizzes_user ON quizzes(user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_quiz_attempts_user ON quiz_attempts(user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_study_plans_user ON study_plans(user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_study_tasks_user ON study_tasks(user_id)")

    # Backfill user_id on child tables where student already links to a user
    for tbl in ("chat_sessions", "documents", "quizzes", "quiz_attempts", "study_plans", "study_tasks"):
        conn.execute(
            f"""
            UPDATE {tbl}
            SET user_id = (SELECT s.user_id FROM students s WHERE s.id = {tbl}.student_id)
            WHERE user_id IS NULL
              AND EXISTS (SELECT 1 FROM students s WHERE s.id = {tbl}.student_id AND s.user_id IS NOT NULL)
            """
        )


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Create a configured SQLite connection with row_factory and WAL mode."""
    target = Path(db_path) if db_path else CONFIG.db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Transactional context manager for SQLite operations."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str | None = None) -> Path:
    """Initialize database schema, run safe migrations, and preserve legacy data."""
    target = Path(db_path) if db_path else CONFIG.db_path
    with db_session(target) as conn:
        conn.executescript(SCHEMA_SQL)
        _apply_migrations(conn)
    return target
