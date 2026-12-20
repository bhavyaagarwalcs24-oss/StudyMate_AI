"""Dashboard home page for StudyMate AI."""

from __future__ import annotations

from datetime import date
import html
import streamlit as st

from database.repositories import (
    ChatRepository,
    DocumentRepository,
    QuizRepository,
    StudyPlannerRepository,
)
from services.analytics_service import compute_overall_stats
from ui.components import (
    navigate_to,
    render_api_key_warning,
    render_feature_card,
    render_hero,
    render_kpi_card,
    render_priority_badge,
)


def render_dashboard(student: dict) -> None:
    student_id = int(student["id"])
    student_name = student.get("name", "Student")

    attempts = QuizRepository().list_attempts(student_id)
    tasks = StudyPlannerRepository().list_tasks(student_id)
    docs = DocumentRepository().list_documents(student_id)
    sessions = ChatRepository().list_sessions(student_id)
    stats = compute_overall_stats(attempts, tasks, docs, sessions)

    render_hero(
        title=f"Welcome back, {student_name}! 👋",
        subtitle=(
            "Your personal AI tutor powered by Google Gemini & Agent Development Kit (ADK). "
            "Ask questions, summarize lecture PDFs, practice MCQs, plan exams, and track your growth."
        ),
        pill="STUDYMATE AI • PERSONAL LEARNING WORKSPACE",
    )

    render_api_key_warning()

    # KPI Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Average Quiz Score",
            f"{stats['avg_score']}%" if stats["total_attempts"] else "—",
            f"{stats['total_attempts']} attempt(s) recorded" if stats["total_attempts"] else "Take your first quiz",
        )
    with c2:
        render_kpi_card(
            "Study Task Progress",
            f"{stats['task_completion_pct']}%" if stats["total_tasks"] else "0%",
            f"{stats['completed_tasks']} / {stats['total_tasks']} completed",
        )
    with c3:
        render_kpi_card(
            "PDFs Processed",
            str(stats["documents_count"]),
            "Saved in your library",
        )
    with c4:
        render_kpi_card(
            "Tutor Chats",
            str(stats["chat_sessions_count"]),
            f"Best quiz: {stats['best_score']}%" if stats["total_attempts"] else "ADK multi-agent ready",
        )

    st.markdown("### Explore Study Tools")
    f1, f2, f3, f4 = st.columns(4)
    with f1:
        render_feature_card(
            "💬",
            "AI Study Chat",
            "Chat with specialized ADK agents for simple, detailed, or step-by-step explanations across any subject.",
            accent="",
        )
        if st.button("Open AI Tutor", key="dash_go_chat", use_container_width=True, type="primary"):
            navigate_to("AI Study Chat")
    with f2:
        render_feature_card(
            "📄",
            "PDF Summarizer",
            "Upload notes or textbook chapters to get short summaries, detailed guides, key topics, and revision notes.",
            accent="teal",
        )
        if st.button("Summarize PDF", key="dash_go_pdf", use_container_width=True):
            navigate_to("PDF Summarizer")
    with f3:
        render_feature_card(
            "📝",
            "MCQ Generator",
            "Create 4-option quizzes from topics or uploaded PDFs, attempt them interactively, and get instant grading.",
            accent="amber",
        )
        if st.button("Start Quiz", key="dash_go_mcq", use_container_width=True):
            navigate_to("MCQ Generator")
    with f4:
        render_feature_card(
            "📅",
            "Study Planner",
            "Build a realistic exam timetable based on your exam dates, priorities, and daily hours. Track every task.",
            accent="rose",
        )
        if st.button("Plan Schedule", key="dash_go_plan", use_container_width=True):
            navigate_to("Study Planner")

    st.markdown("---")
    left, right = st.columns([1.15, 1])

    with left:
        st.markdown("#### ⏳ Upcoming Study Tasks")
        pending = [t for t in tasks if not int(t.get("is_completed", 0))]
        if not pending:
            st.info("No pending study tasks right now. Head to **Study Planner** to generate a timetable!")
        else:
            today_str = date.today().isoformat()
            for task in pending[:5]:
                is_due_today = task["scheduled_date"] == today_str
                due_tag = " · Due Today" if is_due_today else ""
                safe_subj = html.escape(str(task["subject"]))
                safe_topic = html.escape(str(task["topic"]))
                safe_date = html.escape(str(task["scheduled_date"]))
                st.markdown(
                    f"""
                    <div class="sm-panel" style="padding:0.8rem 1rem; margin-bottom:0.55rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <strong style="color:#1E293B;">{safe_subj}: {safe_topic}</strong>
                            {render_priority_badge(task['priority'])}
                        </div>
                        <div style="font-size:0.82rem; color:#475569; margin-top:0.25rem;">
                            Scheduled: {safe_date} • {task['duration_hours']}h{due_tag}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with right:
        st.markdown("#### 🏆 Recent Quiz Results")
        if not attempts:
            st.info("You haven't attempted any quizzes yet. Generate one in **MCQ Generator** to track progress!")
        else:
            for att in attempts[:5]:
                pct = float(att["percentage"])
                color = "#16A34A" if pct >= 75 else ("#D97706" if pct >= 50 else "#DC2626")
                safe_title = html.escape(str(att.get("quiz_title", "Quiz")))
                safe_att_subj = html.escape(str(att["subject"]))
                safe_diff = html.escape(str(att["difficulty"]))
                st.markdown(
                    f"""
                    <div class="sm-panel" style="padding:0.8rem 1rem; margin-bottom:0.55rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <strong style="color:#1E293B;">{safe_title}</strong>
                            <span style="color:{color}; font-weight:800;">{pct:.0f}%</span>
                        </div>
                        <div style="font-size:0.82rem; color:#475569; margin-top:0.25rem;">
                            {safe_att_subj} • {att['score']}/{att['total_questions']} correct • {safe_diff}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
