"""MCQ Generator & interactive quiz attempt page."""

from __future__ import annotations

import html
import time
import streamlit as st

from config import COMMON_SUBJECTS
from database.repositories import DocumentRepository, QuizRepository
from services.quiz_service import QuizService, grade_quiz_attempt
from ui.components import (
    get_gemini_status,
    record_gemini_runtime_error,
    record_gemini_runtime_success,
    render_api_key_warning,
)
from utils.error_handlers import StudyMateAPIError


def _render_quiz_review(result: dict) -> None:
    """Display final score summary and detailed explanation per question."""
    pct = result["percentage"]
    if pct >= 85:
        st.success(f"🎉 **{result['grade_label']}!** You scored **{result['score']} / {result['total_questions']} ({pct:.1f}%)**")
    elif pct >= 60:
        st.info(f"👍 **{result['grade_label']}!** You scored **{result['score']} / {result['total_questions']} ({pct:.1f}%)**")
    else:
        st.warning(f"📚 **{result['grade_label']}.** You scored **{result['score']} / {result['total_questions']} ({pct:.1f}%)**")

    c1, c2, c3 = st.columns(3)
    c1.metric("Score", f"{result['score']} / {result['total_questions']}")
    c2.metric("Accuracy", f"{pct:.1f}%")
    c3.metric("Incorrect / Skipped", result["total_questions"] - result["score"])

    st.markdown("### Answer Review & Explanations")
    for ans in result["answers"]:
        cls = "sm-review-ok" if ans["is_correct"] else "sm-review-bad"
        icon = "✅" if ans["is_correct"] else "❌"
        st.markdown(
            f"""
            <div class="{cls}">
                <strong>{icon} Q{ans['question_index'] + 1}. {html.escape(ans['question'])}</strong><br/>
                <span style="font-size:0.88rem;">
                    <b>Your Answer:</b> {html.escape(ans['selected_text'])}<br/>
                    <b>Correct Answer:</b> {html.escape(ans['correct_text'])}<br/>
                    <b>Explanation:</b> {html.escape(ans['explanation'])}
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_mcq_generator(student: dict) -> None:
    student_id = int(student["id"])
    owner_user_id = student.get("user_id")
    quiz_repo = QuizRepository()
    doc_repo = DocumentRepository()

    st.markdown("## 📝 MCQ Generator & Interactive Quiz")
    st.caption("Generate 4-option multiple-choice questions from any topic or uploaded PDF, attempt them, and save scores automatically.")

    key_ok = render_api_key_warning()

    tab_gen, tab_take, tab_hist = st.tabs(["✨ Generate New Quiz", "🎯 Take Active Quiz", "📚 Saved Quizzes"])

    with tab_gen:
        source_choice = st.radio(
            "Question Source",
            ["Enter a Topic", "Use Uploaded PDF"],
            horizontal=True,
            key="mcq_source_choice",
        )

        with st.form("generate_mcq_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                subject = st.selectbox("Subject", COMMON_SUBJECTS, index=0, key="mcq_subject")
            with c2:
                difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1, key="mcq_difficulty")
            with c3:
                num_questions = st.slider("Number of Questions", min_value=3, max_value=15, value=5, key="mcq_num")

            topic_input = ""
            selected_doc_id = None

            if source_choice == "Enter a Topic":
                topic_input = st.text_input(
                    "Topic / Chapter Name",
                    placeholder="e.g., Photosynthesis, TCP vs UDP, Quadratic Equations, French Revolution",
                )
            else:
                docs = doc_repo.list_documents(student_id)
                if not docs:
                    st.warning("No uploaded PDFs found. Upload one in **PDF Summarizer** first, or switch to **Enter a Topic**.")
                else:
                    doc_map = {d["id"]: f"{d['filename']} ({d['subject']}, {d['page_count']}p)" for d in docs}
                    selected_doc_id = st.selectbox(
                        "Select Uploaded PDF",
                        options=[d["id"] for d in docs],
                        format_func=lambda did: doc_map[did],
                    )

            submitted = st.form_submit_button("Generate MCQs with Gemini", type="primary", use_container_width=True)

        if submitted:
            if not key_ok or not get_gemini_status().get("ok"):
                status_msg = get_gemini_status().get("message", "Please verify `GEMINI_API_KEY` in `.env`.")
                st.error(f"Cannot generate MCQs: {status_msg}")
            elif source_choice == "Enter a Topic" and not topic_input.strip():
                st.error("Please enter a topic.")
            elif source_choice == "Use Uploaded PDF" and not selected_doc_id:
                st.error("Please select an uploaded PDF.")
            else:
                service = QuizService()
                with st.spinner(f"Generating {num_questions} {difficulty.lower()} MCQs using Gemini..."):
                    try:
                        questions = None
                        title = ""
                        source_type = "topic"
                        source_ref = ""
                        if source_choice == "Enter a Topic":
                            questions = service.generate_from_topic(
                                topic=topic_input.strip(),
                                subject=subject,
                                num_questions=num_questions,
                                difficulty=difficulty,
                            )
                            title = f"{topic_input.strip()[:60]} ({difficulty})"
                            source_type = "topic"
                            source_ref = topic_input.strip()
                        else:
                            doc = doc_repo.get_document(selected_doc_id, student_id=student_id)
                            if not doc or not doc.get("extracted_text"):
                                st.error("Selected document has no readable text.")
                            else:
                                questions = service.generate_from_text(
                                    document_text=doc["extracted_text"],
                                    source_name=doc["filename"],
                                    subject=subject,
                                    num_questions=num_questions,
                                    difficulty=difficulty,
                                )
                                title = f"PDF Quiz: {doc['filename'][:50]}"
                                source_type = "pdf"
                                source_ref = doc["filename"]

                        if questions:
                            record_gemini_runtime_success()
                            quiz_id = quiz_repo.create_quiz(
                                student_id=student_id,
                                user_id=owner_user_id,
                                title=title,
                                subject=subject,
                                source_type=source_type,
                                source_ref=source_ref,
                                difficulty=difficulty,
                                questions=questions,
                            )
                            st.session_state["active_quiz_id"] = quiz_id
                            st.session_state["quiz_start_ts"] = time.time()
                            st.session_state.pop("last_quiz_result", None)
                            st.success(f"Generated {len(questions)} MCQs! Switch to the **Take Active Quiz** tab to begin.")
                    except StudyMateAPIError as exc:
                        record_gemini_runtime_error(exc.code, exc.user_message)
                        st.error(exc.user_message)
                    except Exception as exc:
                        st.error(f"Quiz generation failed: {exc}")

    with tab_take:
        active_quiz_id = st.session_state.get("active_quiz_id")
        if not active_quiz_id:
            quizzes = quiz_repo.list_quizzes(student_id, limit=1)
            if quizzes:
                active_quiz_id = quizzes[0]["id"]
                st.session_state["active_quiz_id"] = active_quiz_id

        if not active_quiz_id:
            st.info("No active quiz yet. Generate your first quiz in the **Generate New Quiz** tab!")
        else:
            quiz = quiz_repo.get_quiz_with_questions(active_quiz_id, student_id=student_id)
            if not quiz:
                st.info("Selected quiz was not found.")
            else:
                st.markdown(f"### {quiz['title']}")
                st.caption(f"Subject: **{quiz['subject']}** • Difficulty: **{quiz['difficulty']}** • {len(quiz['questions'])} Questions")

                last_result = st.session_state.get("last_quiz_result")
                if last_result and last_result.get("quiz_id") == quiz["id"]:
                    _render_quiz_review(last_result["data"])
                    if st.button("🔁 Retake This Quiz", key="retake_quiz_btn"):
                        st.session_state.pop("last_quiz_result", None)
                        st.session_state["quiz_start_ts"] = time.time()
                        st.rerun()
                else:
                    if "quiz_start_ts" not in st.session_state:
                        st.session_state["quiz_start_ts"] = time.time()

                    with st.form(f"attempt_quiz_form_{quiz['id']}"):
                        selected_indices: list[int | None] = []
                        option_letters = ["A", "B", "C", "D"]
                        for idx, q in enumerate(quiz["questions"]):
                            st.markdown(f"**Q{idx + 1}. {q['question_text']}**")
                            opts = q["options"]
                            choice = st.radio(
                                f"Select answer for Q{idx + 1}",
                                options=list(range(len(opts))),
                                format_func=lambda i, _opts=opts: f"{option_letters[i]}) {_opts[i]}",
                                index=None,
                                key=f"q_{quiz['id']}_{idx}",
                                label_visibility="collapsed",
                            )
                            selected_indices.append(choice)
                            st.markdown("---")

                        submit_quiz = st.form_submit_button("✅ Submit Quiz & Calculate Score", type="primary", use_container_width=True)

                    if submit_quiz:
                        elapsed = int(max(0, time.time() - st.session_state.get("quiz_start_ts", time.time())))
                        graded = grade_quiz_attempt(quiz["questions"], selected_indices)
                        quiz_repo.record_attempt(
                            quiz_id=quiz["id"],
                            student_id=student_id,
                            user_id=owner_user_id,
                            subject=quiz["subject"],
                            difficulty=quiz["difficulty"],
                            score=graded["score"],
                            total_questions=graded["total_questions"],
                            answers=graded["answers"],
                            time_taken_seconds=elapsed,
                        )
                        st.session_state["last_quiz_result"] = {
                            "quiz_id": quiz["id"],
                            "data": graded,
                        }
                        st.rerun()

    with tab_hist:
        quizzes = quiz_repo.list_quizzes(student_id)
        if not quizzes:
            st.info("No saved quizzes yet.")
        else:
            for q in quizzes:
                with st.container(border=True):
                    c1, c2 = st.columns([3.5, 1])
                    with c1:
                        best_txt = f"{q['best_score']:.0f}%" if q["best_score"] is not None else "Not attempted"
                        st.markdown(f"**{q['title']}**")
                        st.caption(
                            f"{q['subject']} • {q['difficulty']} • {q['num_questions']} Qs • "
                            f"Attempts: {q['attempt_count']} • Best: {best_txt}"
                        )
                    with c2:
                        if st.button("Take / Retake", key=f"open_quiz_{q['id']}", use_container_width=True):
                            st.session_state["active_quiz_id"] = q["id"]
                            st.session_state.pop("last_quiz_result", None)
                            st.session_state["quiz_start_ts"] = time.time()
                            st.session_state["quiz_loaded_notice"] = f"Loaded **{q['title']}**! Switch to the **Take Active Quiz** tab to start."
                            st.rerun()
            if "quiz_loaded_notice" in st.session_state:
                st.info(st.session_state.pop("quiz_loaded_notice"))
