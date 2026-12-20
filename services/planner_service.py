"""Deadline-aware personalized study timetable generator."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any


PRIORITY_WEIGHT = {"High": 3, "Medium": 2, "Low": 1}


def generate_study_timetable(
    items: list[dict[str, Any]],
    daily_hours: float = 3.0,
    start_date: date | None = None,
    include_revision_day: bool = True,
) -> tuple[list[dict[str, Any]], date, date]:
    """Generate a personalized, exam-date-aware study timetable.

    Each entry in `items` should contain:
    - subject: str
    - topics: list[str] (or comma-separated str in 'topic')
    - exam_date: date | str (YYYY-MM-DD)
    - priority: 'High' | 'Medium' | 'Low'

    Algorithm:
    - Expands subjects into concrete study sessions (topics + final revision session).
    - Sorts sessions by earliest exam date, then highest priority.
    - Packs sessions across consecutive calendar days respecting `daily_hours`
      without scheduling a topic after its exam date whenever possible.
    Returns (scheduled_tasks, start_date, end_date).
    """
    if not items:
        raise ValueError("Add at least one subject and topic to generate a timetable.")

    today = start_date or date.today()
    safe_daily = max(0.5, min(14.0, float(daily_hours)))

    expanded: list[dict[str, Any]] = []
    max_exam_date = today

    for raw in items:
        subject = str(raw.get("subject", "General")).strip() or "General"
        priority = str(raw.get("priority", "Medium")).strip()
        if priority not in PRIORITY_WEIGHT:
            priority = "Medium"

        exam_val = raw.get("exam_date")
        if isinstance(exam_val, str) and exam_val.strip():
            exam_dt = date.fromisoformat(exam_val.strip())
        elif isinstance(exam_val, date):
            exam_dt = exam_val
        else:
            exam_dt = today + timedelta(days=7)

        if exam_dt < today:
            exam_dt = today
        if exam_dt > max_exam_date:
            max_exam_date = exam_dt

        topics_list = raw.get("topics")
        if isinstance(topics_list, str):
            topics = [t.strip() for t in topics_list.split(",") if t.strip()]
        elif isinstance(topics_list, list):
            topics = [str(t).strip() for t in topics_list if str(t).strip()]
        else:
            topics = []

        if not topics:
            topics = [f"{subject} Core Concepts"]

        days_available = max(1, (exam_dt - today).days + 1)
        weight = PRIORITY_WEIGHT[priority]
        base_duration = 1.5 if priority == "High" else (1.0 if priority == "Medium" else 0.75)

        for topic in topics:
            expanded.append(
                {
                    "subject": subject,
                    "topic": topic,
                    "exam_date": exam_dt,
                    "priority": priority,
                    "weight": weight,
                    "duration_hours": round(min(base_duration, safe_daily), 2),
                    "notes": f"Study & take short notes. Target exam: {exam_dt.isoformat()}",
                    "is_revision": False,
                }
            )

        if include_revision_day and days_available >= 2:
            expanded.append(
                {
                    "subject": subject,
                    "topic": f"Revision & Practice MCQs — {subject}",
                    "exam_date": exam_dt,
                    "priority": priority,
                    "weight": weight,
                    "duration_hours": round(min(1.5 if priority == "High" else 1.0, safe_daily), 2),
                    "notes": f"Active recall & self-quiz before the {exam_dt.isoformat()} exam.",
                    "is_revision": True,
                }
            )

    # Study sessions first (by exam date, priority), revisions anchored close to exam date
    expanded.sort(
        key=lambda t: (
            t["exam_date"],
            1 if t["is_revision"] else 0,
            -t["weight"],
            t["subject"].lower(),
        )
    )

    day_used: dict[date, float] = {}
    scheduled: list[dict[str, Any]] = []

    for task in expanded:
        dur = task["duration_hours"]
        exam_dt = task["exam_date"]

        if task["is_revision"]:
            # Prefer the day right before exam, else earliest available before/on exam
            preferred = exam_dt - timedelta(days=1) if exam_dt > today else today
            chosen = None
            cursor = preferred
            while cursor >= today:
                if day_used.get(cursor, 0.0) + dur <= safe_daily + 1e-6:
                    chosen = cursor
                    break
                cursor -= timedelta(days=1)
            if chosen is None:
                chosen = preferred
        else:
            chosen = None
            cursor = today
            while cursor <= exam_dt:
                if day_used.get(cursor, 0.0) + dur <= safe_daily + 1e-6:
                    chosen = cursor
                    break
                cursor += timedelta(days=1)
            if chosen is None:
                # Overbooked before exam — place on the lightest day up to exam_dt
                span = [today + timedelta(days=i) for i in range((exam_dt - today).days + 1)]
                chosen = min(span, key=lambda d: day_used.get(d, 0.0))

        day_used[chosen] = round(day_used.get(chosen, 0.0) + dur, 2)
        scheduled.append(
            {
                "subject": task["subject"],
                "topic": task["topic"],
                "exam_date": exam_dt.isoformat(),
                "scheduled_date": chosen.isoformat(),
                "duration_hours": dur,
                "priority": task["priority"],
                "notes": task["notes"],
            }
        )

    scheduled.sort(
        key=lambda t: (
            t["scheduled_date"],
            -PRIORITY_WEIGHT.get(t["priority"], 2),
            t["subject"].lower(),
        )
    )

    end_date = max(date.fromisoformat(t["scheduled_date"]) for t in scheduled)
    return scheduled, today, end_date
