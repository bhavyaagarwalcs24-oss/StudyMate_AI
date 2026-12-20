"""Smart Study Planner page with deadline-aware timetable generator & task tracking."""

from __future__ import annotations

from datetime import date, timedelta
import html
import uuid
import pandas as pd
import streamlit as st

from config import COMMON_SUBJECTS
from database.repositories import StudyPlannerRepository
from services.gemini_service import GeminiService
from services.planner_service import generate_study_timetable
from ui.components import (
    get_gemini_status,
    record_gemini_runtime_error,
    record_gemini_runtime_success,
    render_priority_badge,
)
from utils.error_handlers import StudyMateAPIError


def render_study_planner(student: dict) -> None:
    student_id = int(student["id"])
    owner_user_id = student.get("user_id")
    repo = StudyPlannerRepository()

    st.markdown("## 📅 Smart Study Planner")
    st.caption(
        "Add your subjects, topics, and exam dates to generate a personalized timetable. "
        "Mark tasks complete to save your progress in SQLite."
    )

    tab_tasks, tab_gen, tab_plans = st.tabs(
        ["✅ My Study Tasks", "🗓️ Generate Timetable", "📂 Saved Study Plans"]
    )

    # TAB 1: Active task tracker
    with tab_tasks:
        all_tasks = repo.list_tasks(student_id, include_completed=True)
        total = len(all_tasks)
        done = sum(1 for t in all_tasks if int(t.get("is_completed", 0)) == 1)
        pct = (done / total) if total > 0 else 0.0

        c1, c2, c3 = st.columns([2, 1, 1])
        with c1:
            st.progress(pct, text=f"Overall completion: {done} / {total} tasks ({pct * 100:.0f}%)")
        with c2:
            filter_mode = st.selectbox(
                "Filter Status",
                ["All Tasks", "Pending Only", "Completed Only"],
                label_visibility="collapsed",
                key="task_filter_mode",
            )
        with c3:
            today_str = date.today().isoformat()
            st.caption(f"Today: **{today_str}**")

        with st.expander("➕ Quick Add Single Study Task"):
            with st.form("quick_add_task_form"):
                qa1, qa2, qa3 = st.columns(3)
                with qa1:
                    q_subject = st.selectbox("Subject", COMMON_SUBJECTS, key="qa_subj")
                with qa2:
                    q_sched = st.date_input("Study Date", value=date.today(), key="qa_date")
                with qa3:
                    q_prio = st.selectbox("Priority", ["High", "Medium", "Low"], index=1, key="qa_prio")
                qa4, qa5, qa6 = st.columns([2, 1, 1])
                with qa4:
                    q_topic = st.text_input("Topic", placeholder="e.g., Chapter 4: Thermodynamics")
                with qa5:
                    q_hours = st.number_input("Hours", min_value=0.25, max_value=10.0, value=1.0, step=0.25)
                with qa6:
                    q_exam = st.date_input("Exam Date", value=date.today() + timedelta(days=7), key="qa_exam")
                q_notes = st.text_input("Notes (optional)", placeholder="e.g., Solve 10 practice problems")
                if st.form_submit_button("Add Task", type="primary"):
                    if not q_topic.strip():
                        st.error("Please enter a topic name.")
                    else:
                        repo.add_single_task(
                            student_id=student_id,
                            user_id=owner_user_id,
                            subject=q_subject,
                            topic=q_topic.strip(),
                            scheduled_date=q_sched.isoformat(),
                            duration_hours=float(q_hours),
                            priority=q_prio,
                            exam_date=q_exam.isoformat(),
                            notes=q_notes.strip(),
                        )
                        st.success("Task added to your planner!")
                        st.rerun()

        if filter_mode == "Pending Only":
            shown_tasks = [t for t in all_tasks if not int(t.get("is_completed", 0))]
        elif filter_mode == "Completed Only":
            shown_tasks = [t for t in all_tasks if int(t.get("is_completed", 0))]
        else:
            shown_tasks = all_tasks

        if not shown_tasks:
            st.info("No matching tasks found. Use **Generate Timetable** or **Quick Add Single Study Task** above!")
        else:
            for t in shown_tasks:
                is_done = bool(int(t.get("is_completed", 0)))
                with st.container(border=True):
                    col_chk, col_info, col_del = st.columns([0.5, 4.5, 0.7])
                    with col_chk:
                        new_val = st.checkbox(
                            "Done",
                            value=is_done,
                            key=f"chk_task_{t['id']}",
                            label_visibility="collapsed",
                        )
                        if new_val != is_done:
                            repo.set_task_completed(t["id"], new_val, student_id=student_id)
                            st.rerun()
                    with col_info:
                        safe_subj = html.escape(str(t["subject"]))
                        safe_topic = html.escape(str(t["topic"]))
                        title_html = (
                            f"<del>{safe_subj}: {safe_topic}</del>"
                            if is_done
                            else f"<strong>{safe_subj}: {safe_topic}</strong>"
                        )
                        st.markdown(f"{title_html} &nbsp; {render_priority_badge(t['priority'])}", unsafe_allow_html=True)
                        meta = f"📅 Study: `{t['scheduled_date']}` • ⏱️ `{t['duration_hours']}h`"
                        if t.get("exam_date"):
                            meta += f" • 🎯 Exam: `{t['exam_date']}`"
                        if t.get("notes"):
                            meta += f" • _{t['notes']}_"
                        st.caption(meta)
                    with col_del:
                        if st.button("🗑️", key=f"del_task_{t['id']}", help="Delete task"):
                            repo.delete_task(t["id"], student_id=student_id)
                            st.rerun()

    # TAB 2: Personalized Timetable Generator
    with tab_gen:
        st.markdown("#### Configure Your Exam Subjects & Topics")

        if "planner_subjects" not in st.session_state:
            st.session_state["planner_subjects"] = [
                {
                    "row_id": uuid.uuid4().hex[:8],
                    "subject": "Mathematics",
                    "topics": "Calculus Derivatives, Integration, Matrices",
                    "exam_date": date.today() + timedelta(days=7),
                    "priority": "High",
                },
                {
                    "row_id": uuid.uuid4().hex[:8],
                    "subject": "Computer Science",
                    "topics": "Trees & Graphs, Dynamic Programming",
                    "exam_date": date.today() + timedelta(days=10),
                    "priority": "Medium",
                },
            ]
        # Ensure legacy session rows have stable IDs
        for _r in st.session_state["planner_subjects"]:
            if "row_id" not in _r:
                _r["row_id"] = uuid.uuid4().hex[:8]

        plan_title = st.text_input("Study Plan Title", value="Upcoming Exams Plan")
        plan_goal = st.text_input(
            "Primary Study Goal",
            value=student.get("primary_goal", "Complete syllabus and revise before exams"),
        )
        g1, g2, g3 = st.columns(3)
        with g1:
            safe_default_hours = max(0.5, min(14.0, float(student.get("daily_study_hours", 3.0))))
            daily_hours = st.number_input(
                "Daily Study Hours",
                min_value=0.5,
                max_value=14.0,
                value=safe_default_hours,
                step=0.5,
            )
        with g2:
            include_revision = st.checkbox("Auto-add Revision & MCQ Session", value=True)
        with g3:
            use_ai_tips = st.checkbox(
                "Include Gemini Study Strategy",
                value=bool(get_gemini_status().get("ok")),
                help="Calls Gemini API for personalized prioritization and revision tips when Gemini connectivity is verified.",
            )

        st.markdown("##### Subject Rows")
        rows = st.session_state["planner_subjects"]
        updated_rows = []
        remove_idx = None

        for i, row in enumerate(rows):
            rid = row["row_id"]
            with st.container(border=True):
                r1, r2, r3, r4, r5 = st.columns([1.4, 2.5, 1.2, 1.0, 0.45])
                with r1:
                    subj = st.text_input("Subject", value=row["subject"], key=f"ps_subj_{rid}")
                with r2:
                    topics = st.text_input(
                        "Topics (comma-separated)",
                        value=row["topics"],
                        key=f"ps_topics_{rid}",
                    )
                with r3:
                    ex_dt = st.date_input("Exam Date", value=row["exam_date"], key=f"ps_exam_{rid}")
                with r4:
                    prio_opts = ["High", "Medium", "Low"]
                    prio_idx = prio_opts.index(row["priority"]) if row["priority"] in prio_opts else 1
                    prio = st.selectbox("Priority", prio_opts, index=prio_idx, key=f"ps_prio_{rid}")
                with r5:
                    st.markdown("<div style='height:1.7rem;'></div>", unsafe_allow_html=True)
                    if st.button("✖", key=f"ps_rm_{rid}", help="Remove subject") and len(rows) > 1:
                        remove_idx = i
                updated_rows.append(
                    {
                        "row_id": rid,
                        "subject": subj,
                        "topics": topics,
                        "exam_date": ex_dt,
                        "priority": prio,
                    }
                )

        if remove_idx is not None:
            updated_rows.pop(remove_idx)
            st.session_state["planner_subjects"] = updated_rows
            st.rerun()
        else:
            st.session_state["planner_subjects"] = updated_rows

        bc1, bc2 = st.columns([1, 2])
        with bc1:
            if st.button("➕ Add Another Subject", use_container_width=True):
                st.session_state["planner_subjects"].append(
                    {
                        "row_id": uuid.uuid4().hex[:8],
                        "subject": "",
                        "topics": "",
                        "exam_date": date.today() + timedelta(days=12),
                        "priority": "Medium",
                    }
                )
                st.rerun()
        with bc2:
            gen_clicked = st.button("🚀 Generate & Save Study Timetable", type="primary", use_container_width=True)

        if gen_clicked:
            valid_items = [r for r in updated_rows if r["subject"].strip() and r["topics"].strip()]
            if not valid_items:
                st.error("Please fill in at least one subject and topic.")
            else:
                scheduled, start_dt, end_dt = generate_study_timetable(
                    items=valid_items,
                    daily_hours=daily_hours,
                    start_date=date.today(),
                    include_revision_day=include_revision,
                )

                ai_advice = ""
                ai_generated = False
                if use_ai_tips:
                    api_status = get_gemini_status()
                    if not api_status.get("ok"):
                        st.info(f"Timetable generated locally! Gemini strategy skipped: {api_status.get('message', '')}")
                    else:
                        with st.spinner("Asking Gemini for personalized study strategy..."):
                            try:
                                summary_lines = [
                                    f"- {it['subject']} ({it['priority']} priority, Exam: {it['exam_date']}): {it['topics']}"
                                    for it in valid_items
                                ]
                                ai_advice = GeminiService().generate_study_advice(
                                    subjects_summary="\n".join(summary_lines),
                                    goal=plan_goal,
                                    daily_hours=daily_hours,
                                )
                                record_gemini_runtime_success()
                                ai_generated = True
                            except StudyMateAPIError as exc:
                                record_gemini_runtime_error(exc.code, exc.user_message)
                                st.warning(f"Timetable saved, but AI strategy could not be fetched: {exc.user_message}")

                plan_id = repo.create_plan(
                    student_id=student_id,
                    user_id=owner_user_id,
                    title=plan_title.strip() or "Study Plan",
                    goal=plan_goal.strip(),
                    daily_hours=daily_hours,
                    start_date=start_dt.isoformat(),
                    end_date=end_dt.isoformat(),
                    tasks=scheduled,
                    ai_advice=ai_advice,
                    ai_generated=ai_generated,
                )
                st.success(f"Saved study plan #{plan_id} with **{len(scheduled)} scheduled tasks** ({start_dt} to {end_dt})!")
                preview_df = pd.DataFrame(scheduled)[
                    ["scheduled_date", "subject", "topic", "duration_hours", "priority", "exam_date"]
                ]
                st.dataframe(preview_df, width="stretch", hide_index=True)
                if ai_advice:
                    st.markdown("#### ✨ Gemini Study Strategy")
                    st.markdown(ai_advice)

    # TAB 3: Saved plans history
    with tab_plans:
        plans = repo.list_plans(student_id)
        if not plans:
            st.info("No saved study plans yet. Create one in the **Generate Timetable** tab!")
        else:
            for p in plans:
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        badge = " • ✨ AI Strategy Included" if p.get("ai_generated") else ""
                        st.markdown(f"**{p['title']}**{badge}")
                        st.caption(
                            f"{p['start_date']} → {p['end_date']} • {p['daily_hours']}h/day • "
                            f"Progress: {p['completed_tasks']}/{p['total_tasks']} tasks"
                        )
                        if p.get("goal"):
                            st.write(f"Goal: {p['goal']}")
                        if p.get("ai_advice"):
                            with st.expander("View Gemini Study Strategy"):
                                st.markdown(p["ai_advice"])
                    with c2:
                        if st.button("🗑️ Delete Plan", key=f"del_plan_{p['id']}", use_container_width=True):
                            repo.delete_plan(p["id"], student_id=student_id)
                            st.rerun()
