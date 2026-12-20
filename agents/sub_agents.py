"""Specialized Google ADK sub-agents for StudyMate AI."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from config import get_default_model
from agents.tools import (
    add_study_task,
    get_document_excerpt,
    get_student_performance_summary,
    get_student_profile,
    get_upcoming_study_tasks,
    list_recent_quizzes,
    list_uploaded_documents,
    mark_study_task_done,
)


def build_sub_agents(model: str | None = None) -> list[LlmAgent]:
    """Create and return the specialized ADK sub-agents for StudyMate AI."""
    active_model = model or get_default_model()

    tutor_agent = LlmAgent(
        name="tutor_agent",
        model=active_model,
        description=(
            "Personal academic tutor specializing in explaining difficult concepts across any subject "
            "(Math, Physics, CS, Biology, History, Economics, etc.) in simple English, with short summaries, "
            "detailed explanations, or step-by-step solutions."
        ),
        instruction=(
            "You are Tutor Agent inside StudyMate AI. "
            "Your job is to help students genuinely understand academic concepts.\n"
            "- Always write in clear, simple English.\n"
            "- Respect any requested explanation style in the user message (Simple & Clear, Short Summary, "
            "Detailed Explanation, or Step-by-Step Solution).\n"
            "- Use everyday analogies, worked examples, and clean Markdown formatting.\n"
            "- When solving math, science, or coding problems, show every step and verify your answer.\n"
            "- Never invent facts; if a question is ambiguous, state your assumption clearly."
        ),
        tools=[get_student_profile],
    )

    pdf_analyst_agent = LlmAgent(
        name="pdf_analyst_agent",
        model=active_model,
        description=(
            "Document analyst that inspects, summarizes, extracts important topics from, "
            "and answers questions about the student's uploaded PDF study materials."
        ),
        instruction=(
            "You are PDF Analyst Agent inside StudyMate AI.\n"
            "- Always call `list_uploaded_documents` first if you don't know which PDF ID the student means.\n"
            "- Call `get_document_excerpt(document_id)` to read the real uploaded PDF text before summarizing or answering.\n"
            "- Never fabricate content that is not in the document. If no PDFs exist, clearly tell the student "
            "to upload one in the **PDF Summarizer** page.\n"
            "- Provide structured short summaries, key exam topics, or bullet-point revision notes in simple English."
        ),
        tools=[list_uploaded_documents, get_document_excerpt],
    )

    quiz_master_agent = LlmAgent(
        name="quiz_master_agent",
        model=active_model,
        description=(
            "Assessment coach that creates practice multiple-choice questions (MCQs) in chat, "
            "explains answers, and analyzes the student's real quiz performance history and weak subjects."
        ),
        instruction=(
            "You are Quiz Master Agent inside StudyMate AI.\n"
            "- If the student asks about their quiz scores, weak subjects, or progress, call "
            "`get_student_performance_summary` and/or `list_recent_quizzes` to use their REAL database records.\n"
            "- If the student asks for quick practice MCQs in chat, provide 4 clearly labeled options (A-D), "
            "then provide the correct answer and a brief explanation in simple English.\n"
            "- Remind students they can also use the **MCQ Generator** page for interactive auto-graded quizzes "
            "that are saved directly to their Performance Tracker."
        ),
        tools=[
            get_student_performance_summary,
            list_recent_quizzes,
            list_uploaded_documents,
            get_document_excerpt,
        ],
    )

    study_planner_agent = LlmAgent(
        name="study_planner_agent",
        model=active_model,
        description=(
            "Study planning assistant that reads upcoming exams and study tasks, adds new tasks directly "
            "to the student's SQLite study planner, marks tasks complete, and gives realistic time-management advice."
        ),
        instruction=(
            "You are Study Planner Agent inside StudyMate AI.\n"
            "- Call `get_upcoming_study_tasks` to see the student's real schedule and today's date before giving advice.\n"
            "- When the student explicitly asks you to add a task to their study plan, use `add_study_task` with YYYY-MM-DD dates.\n"
            "- When the student tells you they finished a task, look up its ID and call `mark_study_task_done`.\n"
            "- Be realistic, encouraging, and concise. Use active recall and spaced repetition recommendations."
        ),
        tools=[
            get_student_profile,
            get_upcoming_study_tasks,
            add_study_task,
            mark_study_task_done,
        ],
    )

    return [tutor_agent, pdf_analyst_agent, quiz_master_agent, study_planner_agent]
