"""CRUD repository functions for StudyMate AI SQLite tables with strict user isolation."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from database.db import db_session, init_db
from utils.validators import sanitize_text


def _resolve_user_id(conn: sqlite3.Connection, student_id: int, user_id: int | None) -> int | None:
    """Resolve user_id from argument or owning students row."""
    if user_id is not None:
        return int(user_id)
    row = conn.execute("SELECT user_id FROM students WHERE id = ?", (int(student_id),)).fetchone()
    if row and row["user_id"] is not None:
        return int(row["user_id"])
    return None


class StudentRepository:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = db_path
        init_db(db_path)

    def get_default_student(self) -> dict[str, Any]:
        """Return the earliest student record (legacy helper — never used for authenticated UI gating)."""
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT * FROM students ORDER BY id ASC LIMIT 1").fetchone()
            return dict(row) if row else {}

    def get_student_by_id(self, student_id: int) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT * FROM students WHERE id = ?", (int(student_id),)).fetchone()
            return dict(row) if row else None

    def get_student_by_user_id(self, user_id: int) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT s.*, u.email AS email
                FROM students s
                JOIN users u ON u.user_id = s.user_id
                WHERE s.user_id = ?
                """,
                (int(user_id),),
            ).fetchone()
            return dict(row) if row else None

    def update_student(
        self,
        student_id: int,
        name: str,
        grade_level: str,
        primary_goal: str,
        daily_study_hours: float,
        user_id: int | None = None,
    ) -> dict[str, Any]:
        clean_name = sanitize_text(name, 100) or "Student"
        with db_session(self.db_path) as conn:
            if user_id is not None:
                conn.execute(
                    """
                    UPDATE students
                    SET name = ?, grade_level = ?, primary_goal = ?, daily_study_hours = ?, updated_at = datetime('now')
                    WHERE id = ? AND user_id = ?
                    """,
                    (
                        clean_name,
                        sanitize_text(grade_level, 80) or "Undergraduate",
                        sanitize_text(primary_goal, 250) or "Exam Preparation",
                        max(0.5, min(14.0, float(daily_study_hours))),
                        int(student_id),
                        int(user_id),
                    ),
                )
                conn.execute(
                    "UPDATE users SET full_name = ? WHERE user_id = ?",
                    (clean_name, int(user_id)),
                )
                row = conn.execute(
                    """
                    SELECT s.*, u.email AS email
                    FROM students s
                    JOIN users u ON u.user_id = s.user_id
                    WHERE s.id = ? AND s.user_id = ?
                    """,
                    (int(student_id), int(user_id)),
                ).fetchone()
            else:
                conn.execute(
                    """
                    UPDATE students
                    SET name = ?, grade_level = ?, primary_goal = ?, daily_study_hours = ?, updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (
                        clean_name,
                        sanitize_text(grade_level, 80) or "Undergraduate",
                        sanitize_text(primary_goal, 250) or "Exam Preparation",
                        max(0.5, min(14.0, float(daily_study_hours))),
                        int(student_id),
                    ),
                )
                row = conn.execute("SELECT * FROM students WHERE id = ?", (int(student_id),)).fetchone()
            return dict(row) if row else {}


class ChatRepository:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = db_path

    def create_session(
        self,
        student_id: int,
        title: str = "New Study Session",
        subject: str = "General",
        user_id: int | None = None,
    ) -> int:
        with db_session(self.db_path) as conn:
            resolved_uid = _resolve_user_id(conn, student_id, user_id)
            cur = conn.execute(
                """
                INSERT INTO chat_sessions (student_id, user_id, title, subject)
                VALUES (?, ?, ?, ?)
                """,
                (
                    int(student_id),
                    resolved_uid,
                    sanitize_text(title, 120) or "New Study Session",
                    sanitize_text(subject, 80) or "General",
                ),
            )
            return int(cur.lastrowid)

    def list_sessions(self, student_id: int, limit: int = 30) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT s.*,
                       (SELECT COUNT(*) FROM chat_messages m WHERE m.session_id = s.id) AS message_count
                FROM chat_sessions s
                WHERE s.student_id = ?
                ORDER BY s.updated_at DESC, s.id DESC
                LIMIT ?
                """,
                (int(student_id), limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_session(self, session_id: int, student_id: int | None = None) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                row = conn.execute(
                    "SELECT * FROM chat_sessions WHERE id = ? AND student_id = ?",
                    (int(session_id), int(student_id)),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (int(session_id),)).fetchone()
            return dict(row) if row else None

    def update_session_title(self, session_id: int, title: str, student_id: int | None = None) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    "UPDATE chat_sessions SET title = ?, updated_at = datetime('now') WHERE id = ? AND student_id = ?",
                    (sanitize_text(title, 120) or "Study Session", int(session_id), int(student_id)),
                )
            else:
                cur = conn.execute(
                    "UPDATE chat_sessions SET title = ?, updated_at = datetime('now') WHERE id = ?",
                    (sanitize_text(title, 120) or "Study Session", int(session_id)),
                )
            return cur.rowcount > 0

    def delete_session(self, session_id: int, student_id: int | None = None) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    "DELETE FROM chat_sessions WHERE id = ? AND student_id = ?",
                    (int(session_id), int(student_id)),
                )
            else:
                cur = conn.execute("DELETE FROM chat_sessions WHERE id = ?", (int(session_id),))
            return cur.rowcount > 0

    def add_message(
        self,
        session_id: int,
        role: str,
        content: str,
        agent_name: str = "",
        tools_used: list[str] | None = None,
        explanation_mode: str = "Simple & Clear",
        student_id: int | None = None,
    ) -> int:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                owner = conn.execute(
                    "SELECT id FROM chat_sessions WHERE id = ? AND student_id = ?",
                    (int(session_id), int(student_id)),
                ).fetchone()
                if not owner:
                    raise PermissionError("Unauthorized access to chat session.")
            cur = conn.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, agent_name, tools_used, explanation_mode)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(session_id),
                    role,
                    content,
                    sanitize_text(agent_name, 100),
                    json.dumps(tools_used or []),
                    sanitize_text(explanation_mode, 60),
                ),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at = datetime('now') WHERE id = ?",
                (int(session_id),),
            )
            return int(cur.lastrowid)

    def get_messages(self, session_id: int, student_id: int | None = None) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                rows = conn.execute(
                    """
                    SELECT m.*
                    FROM chat_messages m
                    JOIN chat_sessions s ON s.id = m.session_id
                    WHERE m.session_id = ? AND s.student_id = ?
                    ORDER BY m.id ASC
                    """,
                    (int(session_id), int(student_id)),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
                    (int(session_id),),
                ).fetchall()
            result = []
            for r in rows:
                item = dict(r)
                try:
                    item["tools_used"] = json.loads(item.get("tools_used") or "[]")
                except json.JSONDecodeError:
                    item["tools_used"] = []
                result.append(item)
            return result

    def clear_messages(self, session_id: int, student_id: int | None = None) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                owner = conn.execute(
                    "SELECT id FROM chat_sessions WHERE id = ? AND student_id = ?",
                    (int(session_id), int(student_id)),
                ).fetchone()
                if not owner:
                    return False
            conn.execute("DELETE FROM chat_messages WHERE session_id = ?", (int(session_id),))
            conn.execute(
                "UPDATE chat_sessions SET updated_at = datetime('now') WHERE id = ?",
                (int(session_id),),
            )
            return True


class DocumentRepository:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = db_path

    def save_document(
        self,
        student_id: int,
        filename: str,
        file_hash: str,
        file_size_bytes: int,
        page_count: int,
        extracted_text: str,
        subject: str = "General",
        status: str = "extracted",
        user_id: int | None = None,
    ) -> int:
        with db_session(self.db_path) as conn:
            resolved_uid = _resolve_user_id(conn, student_id, user_id)
            existing = conn.execute(
                "SELECT id FROM documents WHERE student_id = ? AND file_hash = ?",
                (int(student_id), file_hash),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE documents
                    SET user_id = ?, filename = ?, subject = ?, page_count = ?, char_count = ?, extracted_text = ?, status = ?
                    WHERE id = ? AND student_id = ?
                    """,
                    (
                        resolved_uid,
                        sanitize_text(filename, 200),
                        sanitize_text(subject, 80) or "General",
                        page_count,
                        len(extracted_text),
                        extracted_text,
                        status,
                        existing["id"],
                        int(student_id),
                    ),
                )
                return int(existing["id"])

            cur = conn.execute(
                """
                INSERT INTO documents (
                    student_id, user_id, filename, file_hash, file_size_bytes,
                    page_count, char_count, extracted_text, subject, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(student_id),
                    resolved_uid,
                    sanitize_text(filename, 200),
                    file_hash,
                    file_size_bytes,
                    page_count,
                    len(extracted_text),
                    extracted_text,
                    sanitize_text(subject, 80) or "General",
                    status,
                ),
            )
            return int(cur.lastrowid)

    def update_summaries(
        self,
        doc_id: int,
        short_summary: str,
        detailed_summary: str,
        important_topics: list[str],
        revision_notes: str,
        student_id: int | None = None,
    ) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    """
                    UPDATE documents
                    SET short_summary = ?, detailed_summary = ?, important_topics = ?, revision_notes = ?, status = 'summarized'
                    WHERE id = ? AND student_id = ?
                    """,
                    (
                        short_summary,
                        detailed_summary,
                        json.dumps(important_topics),
                        revision_notes,
                        int(doc_id),
                        int(student_id),
                    ),
                )
            else:
                cur = conn.execute(
                    """
                    UPDATE documents
                    SET short_summary = ?, detailed_summary = ?, important_topics = ?, revision_notes = ?, status = 'summarized'
                    WHERE id = ?
                    """,
                    (
                        short_summary,
                        detailed_summary,
                        json.dumps(important_topics),
                        revision_notes,
                        int(doc_id),
                    ),
                )
            return cur.rowcount > 0

    def list_documents(self, student_id: int) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, student_id, user_id, filename, file_hash, file_size_bytes,
                       page_count, char_count, short_summary, detailed_summary,
                       important_topics, revision_notes, subject, status, created_at
                FROM documents
                WHERE student_id = ?
                ORDER BY id DESC
                """,
                (int(student_id),),
            ).fetchall()
            items = []
            for r in rows:
                d = dict(r)
                try:
                    d["important_topics"] = json.loads(d.get("important_topics") or "[]")
                except json.JSONDecodeError:
                    d["important_topics"] = []
                items.append(d)
            return items

    def get_document(self, doc_id: int, student_id: int | None = None) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                row = conn.execute(
                    "SELECT * FROM documents WHERE id = ? AND student_id = ?",
                    (int(doc_id), int(student_id)),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM documents WHERE id = ?", (int(doc_id),)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["important_topics"] = json.loads(d.get("important_topics") or "[]")
            except json.JSONDecodeError:
                d["important_topics"] = []
            return d

    def delete_document(self, doc_id: int, student_id: int | None = None) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    "DELETE FROM documents WHERE id = ? AND student_id = ?",
                    (int(doc_id), int(student_id)),
                )
            else:
                cur = conn.execute("DELETE FROM documents WHERE id = ?", (int(doc_id),))
            return cur.rowcount > 0


class QuizRepository:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = db_path

    def create_quiz(
        self,
        student_id: int,
        title: str,
        subject: str,
        source_type: str,
        source_ref: str,
        difficulty: str,
        questions: list[dict[str, Any]],
        user_id: int | None = None,
    ) -> int:
        with db_session(self.db_path) as conn:
            resolved_uid = _resolve_user_id(conn, student_id, user_id)
            cur = conn.execute(
                """
                INSERT INTO quizzes (student_id, user_id, title, subject, source_type, source_ref, difficulty, num_questions)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(student_id),
                    resolved_uid,
                    sanitize_text(title, 180),
                    sanitize_text(subject, 80) or "General",
                    source_type,
                    sanitize_text(source_ref, 250),
                    difficulty,
                    len(questions),
                ),
            )
            quiz_id = int(cur.lastrowid)
            for idx, q in enumerate(questions):
                conn.execute(
                    """
                    INSERT INTO quiz_questions (
                        quiz_id, question_index, question_text, options_json, correct_option_index, explanation
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        quiz_id,
                        idx,
                        q["question"],
                        json.dumps(q["options"]),
                        int(q["correct_index"]),
                        q.get("explanation", ""),
                    ),
                )
            return quiz_id

    def get_quiz_with_questions(self, quiz_id: int, student_id: int | None = None) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                quiz_row = conn.execute(
                    "SELECT * FROM quizzes WHERE id = ? AND student_id = ?",
                    (int(quiz_id), int(student_id)),
                ).fetchone()
            else:
                quiz_row = conn.execute("SELECT * FROM quizzes WHERE id = ?", (int(quiz_id),)).fetchone()
            if not quiz_row:
                return None
            quiz = dict(quiz_row)
            q_rows = conn.execute(
                "SELECT * FROM quiz_questions WHERE quiz_id = ? ORDER BY question_index ASC",
                (int(quiz_id),),
            ).fetchall()
            questions = []
            for qr in q_rows:
                qd = dict(qr)
                qd["options"] = json.loads(qd["options_json"])
                questions.append(qd)
            quiz["questions"] = questions
            return quiz

    def list_quizzes(self, student_id: int, limit: int = 40) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT q.*,
                       (SELECT COUNT(*) FROM quiz_attempts a WHERE a.quiz_id = q.id AND a.student_id = ?) AS attempt_count,
                       (SELECT MAX(a.percentage) FROM quiz_attempts a WHERE a.quiz_id = q.id AND a.student_id = ?) AS best_score
                FROM quizzes q
                WHERE q.student_id = ?
                ORDER BY q.id DESC
                LIMIT ?
                """,
                (int(student_id), int(student_id), int(student_id), limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def record_attempt(
        self,
        quiz_id: int,
        student_id: int,
        subject: str,
        difficulty: str,
        score: int,
        total_questions: int,
        answers: list[dict[str, Any]],
        time_taken_seconds: int = 0,
        user_id: int | None = None,
    ) -> int:
        percentage = round((score / total_questions) * 100.0, 2) if total_questions > 0 else 0.0
        with db_session(self.db_path) as conn:
            owner = conn.execute(
                "SELECT id FROM quizzes WHERE id = ? AND student_id = ?",
                (int(quiz_id), int(student_id)),
            ).fetchone()
            if not owner:
                raise PermissionError("Unauthorized access to quiz.")
            resolved_uid = _resolve_user_id(conn, student_id, user_id)
            cur = conn.execute(
                """
                INSERT INTO quiz_attempts (
                    quiz_id, student_id, user_id, subject, difficulty, score,
                    total_questions, percentage, answers_json, time_taken_seconds
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(quiz_id),
                    int(student_id),
                    resolved_uid,
                    sanitize_text(subject, 80) or "General",
                    difficulty,
                    score,
                    total_questions,
                    percentage,
                    json.dumps(answers),
                    max(0, int(time_taken_seconds)),
                ),
            )
            return int(cur.lastrowid)

    def list_attempts(self, student_id: int, subject: str | None = None) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            if subject and subject != "All Subjects":
                rows = conn.execute(
                    """
                    SELECT a.*, q.title AS quiz_title, q.source_type
                    FROM quiz_attempts a
                    JOIN quizzes q ON q.id = a.quiz_id
                    WHERE a.student_id = ? AND a.subject = ?
                    ORDER BY a.completed_at DESC, a.id DESC
                    """,
                    (int(student_id), subject),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT a.*, q.title AS quiz_title, q.source_type
                    FROM quiz_attempts a
                    JOIN quizzes q ON q.id = a.quiz_id
                    WHERE a.student_id = ?
                    ORDER BY a.completed_at DESC, a.id DESC
                    """,
                    (int(student_id),),
                ).fetchall()
            items = []
            for r in rows:
                d = dict(r)
                try:
                    d["answers"] = json.loads(d.get("answers_json") or "[]")
                except json.JSONDecodeError:
                    d["answers"] = []
                items.append(d)
            return items


class StudyPlannerRepository:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = db_path

    def create_plan(
        self,
        student_id: int,
        title: str,
        goal: str,
        daily_hours: float,
        start_date: str,
        end_date: str,
        tasks: list[dict[str, Any]],
        ai_advice: str = "",
        ai_generated: bool = False,
        user_id: int | None = None,
    ) -> int:
        with db_session(self.db_path) as conn:
            resolved_uid = _resolve_user_id(conn, student_id, user_id)
            cur = conn.execute(
                """
                INSERT INTO study_plans (student_id, user_id, title, goal, daily_hours, start_date, end_date, ai_advice, ai_generated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(student_id),
                    resolved_uid,
                    sanitize_text(title, 150),
                    sanitize_text(goal, 300),
                    float(daily_hours),
                    start_date,
                    end_date,
                    ai_advice,
                    1 if ai_generated else 0,
                ),
            )
            plan_id = int(cur.lastrowid)
            for t in tasks:
                conn.execute(
                    """
                    INSERT INTO study_tasks (
                        plan_id, student_id, user_id, subject, topic, exam_date,
                        scheduled_date, duration_hours, priority, notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        plan_id,
                        int(student_id),
                        resolved_uid,
                        sanitize_text(t["subject"], 80),
                        sanitize_text(t["topic"], 200),
                        t.get("exam_date", ""),
                        t["scheduled_date"],
                        float(t.get("duration_hours", 1.0)),
                        t.get("priority", "Medium") if t.get("priority") in ("Low", "Medium", "High") else "Medium",
                        sanitize_text(t.get("notes", ""), 300),
                    ),
                )
            return plan_id

    def add_single_task(
        self,
        student_id: int,
        subject: str,
        topic: str,
        scheduled_date: str,
        duration_hours: float = 1.0,
        priority: str = "Medium",
        exam_date: str = "",
        notes: str = "",
        plan_id: int | None = None,
        user_id: int | None = None,
    ) -> int:
        with db_session(self.db_path) as conn:
            resolved_uid = _resolve_user_id(conn, student_id, user_id)
            cur = conn.execute(
                """
                INSERT INTO study_tasks (
                    plan_id, student_id, user_id, subject, topic, exam_date,
                    scheduled_date, duration_hours, priority, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan_id,
                    int(student_id),
                    resolved_uid,
                    sanitize_text(subject, 80) or "General",
                    sanitize_text(topic, 200),
                    exam_date,
                    scheduled_date,
                    max(0.25, min(12.0, float(duration_hours))),
                    priority if priority in ("Low", "Medium", "High") else "Medium",
                    sanitize_text(notes, 300),
                ),
            )
            return int(cur.lastrowid)

    def list_plans(self, student_id: int) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT p.*,
                       (SELECT COUNT(*) FROM study_tasks t WHERE t.plan_id = p.id AND t.student_id = ?) AS total_tasks,
                       (SELECT COUNT(*) FROM study_tasks t WHERE t.plan_id = p.id AND t.student_id = ? AND t.is_completed = 1) AS completed_tasks
                FROM study_plans p
                WHERE p.student_id = ?
                ORDER BY p.id DESC
                """,
                (int(student_id), int(student_id), int(student_id)),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_tasks(
        self,
        student_id: int,
        plan_id: int | None = None,
        include_completed: bool = True,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM study_tasks WHERE student_id = ?"
        params: list[Any] = [int(student_id)]
        if plan_id is not None:
            query += " AND plan_id = ?"
            params.append(int(plan_id))
        if not include_completed:
            query += " AND is_completed = 0"
        query += " ORDER BY scheduled_date ASC, CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, id ASC"
        with db_session(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def set_task_completed(self, task_id: int, completed: bool, student_id: int | None = None) -> bool:
        completed_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S") if completed else None
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    "UPDATE study_tasks SET is_completed = ?, completed_at = ? WHERE id = ? AND student_id = ?",
                    (1 if completed else 0, completed_at, int(task_id), int(student_id)),
                )
            else:
                cur = conn.execute(
                    "UPDATE study_tasks SET is_completed = ?, completed_at = ? WHERE id = ?",
                    (1 if completed else 0, completed_at, int(task_id)),
                )
            return cur.rowcount > 0

    def delete_task(self, task_id: int, student_id: int | None = None) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    "DELETE FROM study_tasks WHERE id = ? AND student_id = ?",
                    (int(task_id), int(student_id)),
                )
            else:
                cur = conn.execute("DELETE FROM study_tasks WHERE id = ?", (int(task_id),))
            return cur.rowcount > 0

    def delete_plan(self, plan_id: int, student_id: int | None = None) -> bool:
        with db_session(self.db_path) as conn:
            if student_id is not None:
                cur = conn.execute(
                    "DELETE FROM study_plans WHERE id = ? AND student_id = ?",
                    (int(plan_id), int(student_id)),
                )
            else:
                cur = conn.execute("DELETE FROM study_plans WHERE id = ?", (int(plan_id),))
            return cur.rowcount > 0
