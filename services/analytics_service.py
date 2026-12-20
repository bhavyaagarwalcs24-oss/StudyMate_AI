"""Analytics and aggregation helpers for the Performance Tracker & Dashboard."""

from __future__ import annotations

from typing import Any
import pandas as pd


def compute_overall_stats(
    attempts: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    chat_sessions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute summary KPI metrics from database records."""
    total_attempts = len(attempts)
    avg_score = (
        round(sum(float(a["percentage"]) for a in attempts) / total_attempts, 1)
        if total_attempts > 0
        else 0.0
    )
    best_score = (
        round(max(float(a["percentage"]) for a in attempts), 1)
        if total_attempts > 0
        else 0.0
    )
    total_questions_answered = sum(int(a["total_questions"]) for a in attempts)

    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if int(t.get("is_completed", 0)) == 1)
    task_completion_pct = round((completed_tasks / total_tasks) * 100.0, 1) if total_tasks > 0 else 0.0

    total_study_hours_planned = round(sum(float(t.get("duration_hours", 0)) for t in tasks), 1)
    study_hours_completed = round(
        sum(float(t.get("duration_hours", 0)) for t in tasks if int(t.get("is_completed", 0)) == 1),
        1,
    )

    return {
        "total_attempts": total_attempts,
        "avg_score": avg_score,
        "best_score": best_score,
        "total_questions_answered": total_questions_answered,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "task_completion_pct": task_completion_pct,
        "total_study_hours_planned": total_study_hours_planned,
        "study_hours_completed": study_hours_completed,
        "documents_count": len(documents),
        "chat_sessions_count": len(chat_sessions),
    }


def build_attempts_dataframe(attempts: list[dict[str, Any]]) -> pd.DataFrame:
    """Return a clean chronologically sorted DataFrame of quiz attempts."""
    if not attempts:
        return pd.DataFrame(
            columns=[
                "Attempt",
                "Quiz",
                "Subject",
                "Difficulty",
                "Score",
                "Total",
                "Percentage",
                "Completed At",
            ]
        )

    rows = []
    # Sort chronologically for trend charts
    ordered = list(reversed(attempts))
    for idx, a in enumerate(ordered, start=1):
        rows.append(
            {
                "Attempt": idx,
                "Quiz": a.get("quiz_title", f"Quiz #{a['quiz_id']}"),
                "Subject": a.get("subject", "General"),
                "Difficulty": a.get("difficulty", "Medium"),
                "Score": int(a["score"]),
                "Total": int(a["total_questions"]),
                "Percentage": float(a["percentage"]),
                "Completed At": str(a.get("completed_at", "")),
            }
        )
    return pd.DataFrame(rows)


def build_subject_performance_df(attempts: list[dict[str, Any]]) -> pd.DataFrame:
    """Aggregate quiz performance by subject."""
    if not attempts:
        return pd.DataFrame(columns=["Subject", "Attempts", "Average Score (%)", "Best Score (%)"])

    df = build_attempts_dataframe(attempts)
    grouped = (
        df.groupby("Subject", as_index=False)
        .agg(
            Attempts=("Percentage", "count"),
            **{
                "Average Score (%)": ("Percentage", lambda s: round(float(s.mean()), 1)),
                "Best Score (%)": ("Percentage", lambda s: round(float(s.max()), 1)),
            },
        )
        .sort_values("Average Score (%)", ascending=False)
    )
    return grouped


def build_task_status_by_subject_df(tasks: list[dict[str, Any]]) -> pd.DataFrame:
    """Aggregate study task completion counts by subject."""
    if not tasks:
        return pd.DataFrame(columns=["Subject", "Status", "Tasks"])

    rows = []
    for t in tasks:
        rows.append(
            {
                "Subject": t.get("subject", "General"),
                "Status": "Completed" if int(t.get("is_completed", 0)) == 1 else "Pending",
                "Hours": float(t.get("duration_hours", 1.0)),
            }
        )
    df = pd.DataFrame(rows)
    grouped = df.groupby(["Subject", "Status"], as_index=False).agg(
        Tasks=("Status", "count"),
        Hours=("Hours", "sum"),
    )
    return grouped
