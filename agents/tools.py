"""Real Google ADK tool functions strictly scoped to the authenticated student."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from typing import Any, Iterator

from database.repositories import (
    DocumentRepository,
    QuizRepository,
    StudentRepository,
    StudyPlannerRepository,
)
from services.analytics_service import compute_overall_stats

# Stores (student_id, user_id) for the currently executing ADK agent invocation
_ACTIVE_USER_CONTEXT: ContextVar[tuple[int, int | None] | None] = ContextVar(
    "studymate_active_user_context",
    default=None,
)


@contextmanager
def active_user_scope(student_id: int, user_id: int | None = None) -> Iterator[None]:
    """Bind the authenticated student context for ADK tool invocations."""
    token = _ACTIVE_USER_CONTEXT.set((int(student_id), int(user_id) if user_id is not None else None))
    try:
        yield
    finally:
        _ACTIVE_USER_CONTEXT.reset(token)


def _require_student_scope() -> tuple[int, int | None]:
    ctx = _ACTIVE_USER_CONTEXT.get()
    if ctx is None:
        raise PermissionError("No authenticated student context is active for this tool call.")
    return ctx


def list_uploaded_documents() -> dict[str, Any]:
    """List all PDF study documents uploaded by the authenticated student.

    Returns document IDs, filenames, subjects, page counts, and summarization status.
    """
    student_id, _ = _require_student_scope()
    docs = DocumentRepository().list_documents(student_id)
    if not docs:
        return {"count": 0, "documents": [], "message": "No PDFs uploaded yet."}

    summary_list = [
        {
            "id": d["id"],
            "filename": d["filename"],
            "subject": d["subject"],
            "page_count": d["page_count"],
            "char_count": d["char_count"],
            "status": d["status"],
            "important_topics": d["important_topics"][:6],
        }
        for d in docs[:15]
    ]
    return {"count": len(docs), "documents": summary_list}


def get_document_excerpt(document_id: int, max_chars: int = 8000) -> dict[str, Any]:
    """Retrieve extracted text and summary metadata for a PDF owned by the authenticated student.

    Args:
        document_id: The numeric ID of the uploaded document from list_uploaded_documents.
        max_chars: Maximum number of characters to return (capped at 15000).
    """
    student_id, _ = _require_student_scope()
    doc = DocumentRepository().get_document(int(document_id), student_id=student_id)
    if not doc:
        return {"found": False, "error": f"Document ID {document_id} was not found for your account."}

    cap = max(500, min(15000, int(max_chars)))
    text = doc.get("extracted_text", "")
    truncated = len(text) > cap
    return {
        "found": True,
        "id": doc["id"],
        "filename": doc["filename"],
        "subject": doc["subject"],
        "page_count": doc["page_count"],
        "short_summary": doc.get("short_summary", ""),
        "important_topics": doc.get("important_topics", []),
        "excerpt": text[:cap],
        "truncated": truncated,
    }


def get_student_performance_summary() -> dict[str, Any]:
    """Retrieve the authenticated student's real quiz scores, weak/strong subjects, and study progress."""
    student_id, _ = _require_student_scope()
    attempts = QuizRepository().list_attempts(student_id)
    tasks = StudyPlannerRepository().list_tasks(student_id)
    docs = DocumentRepository().list_documents(student_id)
    stats = compute_overall_stats(attempts, tasks, docs, [])

    subject_scores: dict[str, list[float]] = {}
    for a in attempts:
        subj = a.get("subject", "General")
        subject_scores.setdefault(subj, []).append(float(a["percentage"]))

    subject_breakdown = {
        subj: {
            "attempts": len(vals),
            "average_percent": round(sum(vals) / len(vals), 1),
            "best_percent": round(max(vals), 1),
        }
        for subj, vals in subject_scores.items()
    }

    return {
        "overall_stats": stats,
        "subject_breakdown": subject_breakdown,
    }


def list_recent_quizzes(limit: int = 10) -> dict[str, Any]:
    """List recently generated quizzes for the authenticated student.

    Args:
        limit: Maximum number of recent quizzes to return (1-20).
    """
    student_id, _ = _require_student_scope()
    capped = max(1, min(20, int(limit)))
    quizzes = QuizRepository().list_quizzes(student_id, limit=capped)
    return {
        "count": len(quizzes),
        "quizzes": [
            {
                "id": q["id"],
                "title": q["title"],
                "subject": q["subject"],
                "difficulty": q["difficulty"],
                "num_questions": q["num_questions"],
                "attempt_count": q["attempt_count"],
                "best_score": q["best_score"],
            }
            for q in quizzes
        ],
    }


def get_upcoming_study_tasks(include_completed: bool = False) -> dict[str, Any]:
    """Fetch the authenticated student's scheduled study tasks and exam dates from SQLite.

    Args:
        include_completed: If True, also include tasks already marked completed.
    """
    student_id, _ = _require_student_scope()
    tasks = StudyPlannerRepository().list_tasks(
        student_id=student_id,
        include_completed=bool(include_completed),
    )
    return {
        "today": date.today().isoformat(),
        "count": len(tasks),
        "tasks": [
            {
                "id": t["id"],
                "subject": t["subject"],
                "topic": t["topic"],
                "scheduled_date": t["scheduled_date"],
                "exam_date": t["exam_date"],
                "duration_hours": t["duration_hours"],
                "priority": t["priority"],
                "is_completed": bool(t["is_completed"]),
            }
            for t in tasks[:25]
        ],
    }


def add_study_task(
    subject: str,
    topic: str,
    scheduled_date: str,
    duration_hours: float = 1.0,
    priority: str = "Medium",
    exam_date: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Save a new study task to the authenticated student's SQLite study planner.

    Args:
        subject: Academic subject (e.g., Physics, Calculus, Biology).
        topic: Specific topic or chapter to study.
        scheduled_date: Date in YYYY-MM-DD format when the student should study it.
        duration_hours: Planned duration in hours (0.25 to 12.0).
        priority: Priority level: 'High', 'Medium', or 'Low'.
        exam_date: Optional exam date in YYYY-MM-DD format.
        notes: Optional short study note or goal.
    """
    try:
        date.fromisoformat(scheduled_date.strip())
    except ValueError:
        return {"success": False, "error": "scheduled_date must be in YYYY-MM-DD format."}

    if exam_date.strip():
        try:
            date.fromisoformat(exam_date.strip())
        except ValueError:
            exam_date = ""

    clean_priority = priority.strip().title()
    if clean_priority not in ("Low", "Medium", "High"):
        clean_priority = "Medium"

    student_id, user_id = _require_student_scope()
    task_id = StudyPlannerRepository().add_single_task(
        student_id=student_id,
        user_id=user_id,
        subject=subject,
        topic=topic,
        scheduled_date=scheduled_date.strip(),
        duration_hours=float(duration_hours),
        priority=clean_priority,
        exam_date=exam_date.strip(),
        notes=notes,
    )
    return {
        "success": True,
        "task_id": task_id,
        "subject": subject,
        "topic": topic,
        "scheduled_date": scheduled_date.strip(),
        "duration_hours": float(duration_hours),
        "priority": clean_priority,
    }


def mark_study_task_done(task_id: int, completed: bool = True) -> dict[str, Any]:
    """Mark an existing study task owned by the authenticated student as completed or pending.

    Args:
        task_id: Numeric ID of the task from get_upcoming_study_tasks.
        completed: True to mark completed, False to mark pending.
    """
    student_id, _ = _require_student_scope()
    updated = StudyPlannerRepository().set_task_completed(
        int(task_id),
        bool(completed),
        student_id=student_id,
    )
    if not updated:
        return {"success": False, "error": f"Task ID {task_id} was not found for your account."}
    return {"success": True, "task_id": int(task_id), "completed": bool(completed)}


def get_student_profile() -> dict[str, Any]:
    """Fetch the authenticated student's name, grade level, primary study goal, and daily hours."""
    student_id, _ = _require_student_scope()
    profile = StudentRepository().get_student_by_id(student_id)
    if not profile:
        return {}
    return {
        "name": profile.get("name", "Student"),
        "grade_level": profile.get("grade_level", "Undergraduate"),
        "primary_goal": profile.get("primary_goal", ""),
        "daily_study_hours": profile.get("daily_study_hours", 3.0),
    }
