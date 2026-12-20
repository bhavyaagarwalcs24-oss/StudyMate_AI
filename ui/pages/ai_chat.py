"""AI Study Chat page powered by Google ADK multi-agent orchestrator."""

from __future__ import annotations

import streamlit as st

from agents.orchestrator import run_studymate_agent
from config import COMMON_SUBJECTS, EXPLANATION_MODES
from database.repositories import ChatRepository, DocumentRepository
from ui.components import (
    get_gemini_status,
    record_gemini_runtime_error,
    record_gemini_runtime_success,
    render_agent_badges,
    render_api_key_warning,
)
from utils.error_handlers import StudyMateAPIError


STARTER_PROMPTS = [
    "Explain Newton's Second Law in simple English with an example.",
    "Solve 2x² - 7x + 3 = 0 step by step.",
    "Summarize my uploaded PDF and list key exam topics.",
    "Give me 3 practice MCQs on Binary Search Trees.",
    "Check my upcoming study tasks and suggest what to focus on today.",
    "How am I performing on my quizzes so far?",
]


def render_ai_chat(student: dict) -> None:
    student_id = int(student["id"])
    owner_user_id = student.get("user_id")
    chat_repo = ChatRepository()
    doc_repo = DocumentRepository()

    st.markdown("## 💬 AI Study Chat")
    st.caption(
        "Powered by a real **Google ADK multi-agent system** (Tutor, PDF Analyst, Quiz Master, and Study Planner agents) using Gemini."
    )

    key_ok = render_api_key_warning()

    # Load / initialize sessions
    sessions = chat_repo.list_sessions(student_id)
    if not sessions:
        new_id = chat_repo.create_session(student_id, title="Study Session 1", subject="General", user_id=owner_user_id)
        sessions = chat_repo.list_sessions(student_id)
        st.session_state["active_chat_session_id"] = new_id

    session_ids = [s["id"] for s in sessions]
    if st.session_state.get("active_chat_session_id") not in session_ids:
        st.session_state["active_chat_session_id"] = session_ids[0]

    # Top controls row
    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2.2, 1.4, 1.6, 1.2])
    with ctrl1:
        session_labels = {
            s["id"]: f"{s['title']} ({s['message_count']} msgs)"
            for s in sessions
        }
        selected_session_id = st.selectbox(
            "Conversation",
            options=session_ids,
            index=session_ids.index(st.session_state["active_chat_session_id"]),
            format_func=lambda sid: session_labels.get(sid, f"Session {sid}"),
            key="chat_session_picker",
        )
        st.session_state["active_chat_session_id"] = selected_session_id

    with ctrl2:
        subject = st.selectbox("Subject Context", COMMON_SUBJECTS, index=0, key="chat_subject")

    with ctrl3:
        explanation_mode = st.selectbox(
            "Explanation Style",
            list(EXPLANATION_MODES.keys()),
            index=0,
            key="chat_mode",
        )

    with ctrl4:
        st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        with b1:
            if st.button("➕ New", use_container_width=True, help="Start a new chat session"):
                sid = chat_repo.create_session(
                    student_id,
                    title=f"Study Session {len(sessions) + 1}",
                    subject=subject,
                    user_id=owner_user_id,
                )
                st.session_state["active_chat_session_id"] = sid
                st.rerun()
        with b2:
            if st.button("🗑️ Del", use_container_width=True, help="Delete current chat session"):
                chat_repo.delete_session(selected_session_id, student_id=student_id)
                st.session_state.pop("active_chat_session_id", None)
                st.rerun()

    # Optional attached PDF
    docs = doc_repo.list_documents(student_id)
    attached_doc_info = None
    if docs:
        doc_options = [0] + [d["id"] for d in docs]
        doc_label_map = {0: "None (general study chat)"}
        for d in docs:
            doc_label_map[d["id"]] = f"📄 {d['filename']} ({d['subject']}, {d['page_count']}p)"
        chosen_doc_id = st.selectbox(
            "Attach Uploaded PDF (optional — lets PDF Analyst agent inspect it)",
            options=doc_options,
            format_func=lambda did: doc_label_map[did],
            key="chat_attached_pdf",
        )
        if chosen_doc_id:
            attached_doc_info = next((d for d in docs if d["id"] == chosen_doc_id), None)

    st.markdown("---")

    # Fetch messages from SQLite (strictly scoped to authenticated student)
    messages = chat_repo.get_messages(selected_session_id, student_id=student_id)

    # Starter prompts when conversation is empty
    queued_prompt = None
    if not messages:
        st.markdown("#### Quick Prompts to Try")
        p_cols = st.columns(2)
        for idx, sp in enumerate(STARTER_PROMPTS):
            with p_cols[idx % 2]:
                if st.button(sp, key=f"starter_{idx}", use_container_width=True):
                    queued_prompt = sp

    # Render history
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("agent_name"):
                render_agent_badges(msg["agent_name"], msg.get("tools_used"))

    # Chat input
    user_input = st.chat_input("Ask any academic question, request a PDF summary, quiz, or study plan update...")
    prompt_to_send = queued_prompt or user_input

    if prompt_to_send:
        if not key_ok or not get_gemini_status().get("ok"):
            status_msg = get_gemini_status().get("message", "Please verify `GEMINI_API_KEY` in `.env`.")
            st.error(f"Cannot send message: {status_msg}")
        else:
            # Auto-title new session from first question
            if not messages:
                short_title = prompt_to_send.strip()[:42]
                if len(prompt_to_send.strip()) > 42:
                    short_title += "..."
                chat_repo.update_session_title(selected_session_id, short_title, student_id=student_id)

            chat_repo.add_message(
                session_id=selected_session_id,
                role="user",
                content=prompt_to_send,
                explanation_mode=explanation_mode,
                student_id=student_id,
            )
            with st.chat_message("user"):
                st.markdown(prompt_to_send)

            with st.chat_message("assistant"):
                with st.spinner("StudyMate ADK Agent is thinking and checking tools..."):
                    try:
                        reply = run_studymate_agent(
                            user_message=prompt_to_send,
                            user_id=f"user_{owner_user_id or student_id}",
                            session_id=f"session_{selected_session_id}_{len(messages)}",
                            student_id=student_id,
                            owner_user_id=owner_user_id,
                            explanation_mode=explanation_mode,
                            subject=subject,
                            attached_doc_info=attached_doc_info,
                            history=messages,
                        )
                        record_gemini_runtime_success()
                        st.markdown(reply.text)
                        render_agent_badges(reply.agent_name, reply.tools_used)

                        chat_repo.add_message(
                            session_id=selected_session_id,
                            role="assistant",
                            content=reply.text,
                            agent_name=reply.agent_name,
                            tools_used=reply.tools_used,
                            explanation_mode=explanation_mode,
                            student_id=student_id,
                        )
                    except StudyMateAPIError as exc:
                        record_gemini_runtime_error(exc.code, exc.user_message)
                        st.error(exc.user_message)
                    except Exception as exc:
                        st.error(f"Unexpected error: {exc}")

            if queued_prompt:
                st.rerun()

    if messages:
        st.markdown("")
        if st.button("Clear Current Conversation History", key="clear_chat_btn"):
            chat_repo.clear_messages(selected_session_id, student_id=student_id)
            st.success("Conversation cleared.")
            st.rerun()
