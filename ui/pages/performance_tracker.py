"""Performance Tracker & learning analytics page."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from database.repositories import (
    ChatRepository,
    DocumentRepository,
    QuizRepository,
    StudyPlannerRepository,
)
from services.analytics_service import (
    build_attempts_dataframe,
    build_subject_performance_df,
    build_task_status_by_subject_df,
    compute_overall_stats,
)
from ui.components import render_kpi_card


def render_performance_tracker(student: dict) -> None:
    student_id = int(student["id"])
    quiz_repo = QuizRepository()
    planner_repo = StudyPlannerRepository()
    doc_repo = DocumentRepository()
    chat_repo = ChatRepository()

    st.markdown("## 📊 Performance Tracker")
    st.caption("Track quiz accuracy, subject-wise strengths, study task completion, and learning trends.")

    all_attempts = quiz_repo.list_attempts(student_id)
    tasks = planner_repo.list_tasks(student_id, include_completed=True)
    docs = doc_repo.list_documents(student_id)
    sessions = chat_repo.list_sessions(student_id)

    subjects_available = sorted({a.get("subject", "General") for a in all_attempts})
    filter_subject = st.selectbox(
        "Filter Quiz Analytics by Subject",
        ["All Subjects"] + subjects_available,
        key="perf_subject_filter",
    )

    attempts = (
        all_attempts
        if filter_subject == "All Subjects"
        else [a for a in all_attempts if a.get("subject", "General") == filter_subject]
    )
    stats = compute_overall_stats(attempts, tasks, docs, sessions)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Average Score",
            f"{stats['avg_score']}%" if stats["total_attempts"] else "—",
            f"{stats['total_attempts']} quiz attempt(s)",
        )
    with k2:
        render_kpi_card(
            "Best Score",
            f"{stats['best_score']}%" if stats["total_attempts"] else "—",
            f"{stats['total_questions_answered']} questions answered",
        )
    with k3:
        render_kpi_card(
            "Tasks Completed",
            f"{stats['completed_tasks']} / {stats['total_tasks']}",
            f"{stats['task_completion_pct']}% complete",
        )
    with k4:
        render_kpi_card(
            "Study Hours Done",
            f"{stats['study_hours_completed']}h",
            f"of {stats['total_study_hours_planned']}h planned",
        )

    st.markdown("---")
    c_left, c_right = st.columns(2)

    attempts_df = build_attempts_dataframe(attempts)
    subj_df = build_subject_performance_df(all_attempts)
    task_df = build_task_status_by_subject_df(tasks)

    with c_left:
        st.markdown("#### 📈 Quiz Score Trend")
        if attempts_df.empty:
            st.info("Complete quizzes in **MCQ Generator** to see your score trend chart.")
        else:
            line = (
                alt.Chart(attempts_df)
                .mark_line(point=True, strokeWidth=3, color="#4F46E5")
                .encode(
                    x=alt.X("Attempt:O", title="Attempt #"),
                    y=alt.Y("Percentage:Q", title="Score (%)", scale=alt.Scale(domain=[0, 100])),
                    tooltip=["Quiz", "Subject", "Difficulty", "Score", "Total", "Percentage", "Completed At"],
                )
                .properties(height=280, background="#FFFFFF")
                .configure_axis(labelColor="#475569", titleColor="#1E293B", gridColor="#E2E8F0")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(line, width="stretch")

    with c_right:
        st.markdown("#### 📚 Subject-Wise Average Accuracy")
        if subj_df.empty:
            st.info("No subject-wise quiz data yet.")
        else:
            bar = (
                alt.Chart(subj_df)
                .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                .encode(
                    x=alt.X("Subject:N", sort="-y", title="Subject"),
                    y=alt.Y("Average Score (%):Q", scale=alt.Scale(domain=[0, 100])),
                    color=alt.Color("Average Score (%):Q", scale=alt.Scale(scheme="tealblues"), legend=None),
                    tooltip=["Subject", "Attempts", "Average Score (%)", "Best Score (%)"],
                )
                .properties(height=280, background="#FFFFFF")
                .configure_axis(labelColor="#475569", titleColor="#1E293B", gridColor="#E2E8F0")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(bar, width="stretch")

    st.markdown("---")
    t_left, t_right = st.columns(2)

    with t_left:
        st.markdown("#### ✅ Study Tasks by Subject")
        if task_df.empty:
            st.info("No study tasks created yet. Add tasks in **Study Planner**.")
        else:
            stacked = (
                alt.Chart(task_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Subject:N", title="Subject"),
                    y=alt.Y("Tasks:Q", title="Number of Tasks"),
                    color=alt.Color(
                        "Status:N",
                        scale=alt.Scale(domain=["Completed", "Pending"], range=["#0D9488", "#94A3B8"]),
                    ),
                    tooltip=["Subject", "Status", "Tasks", "Hours"],
                )
                .properties(height=260, background="#FFFFFF")
                .configure_axis(labelColor="#475569", titleColor="#1E293B", gridColor="#E2E8F0")
                .configure_legend(labelColor="#1E293B", titleColor="#1E293B")
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(stacked, width="stretch")

    with t_right:
        st.markdown("#### 🎯 Accuracy by Difficulty")
        if attempts_df.empty:
            st.info("Attempt quizzes across Easy, Medium, and Hard difficulties to compare.")
        else:
            diff_df = (
                attempts_df.groupby("Difficulty", as_index=False)
                .agg(Attempts=("Percentage", "count"), **{"Avg Score (%)": ("Percentage", lambda s: round(float(s.mean()), 1))})
            )
            st.bar_chart(diff_df.set_index("Difficulty")["Avg Score (%)"], height=260, color="#4F46E5")

    st.markdown("### 📝 Detailed Quiz Attempt History")
    if attempts_df.empty:
        st.info("Your completed quiz attempts will appear here automatically.")
    else:
        st.dataframe(attempts_df, width="stretch", hide_index=True)
        csv_data = attempts_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Export History to CSV",
            data=csv_data,
            file_name="studymate_quiz_history.csv",
            mime="text/csv",
        )
