"""Root Google ADK orchestrator agent and synchronous runner bridge for Streamlit."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types

from agents.sub_agents import build_sub_agents
from agents.tools import active_user_scope
from config import CONFIG, EXPLANATION_MODES, get_default_model, is_api_key_configured, sync_api_key_env
from utils.error_handlers import StudyMateAPIError, classify_api_error


@dataclass
class AgentReply:
    """Structured response produced by running the StudyMate ADK agent."""

    text: str
    agent_name: str
    tools_used: list[str] = field(default_factory=list)
    events_count: int = 0


def build_root_agent(model: str | None = None) -> LlmAgent:
    """Construct the StudyMate AI multi-agent coordinator using Google ADK."""
    active_model = model or get_default_model()
    sub_agents = build_sub_agents(model=active_model)

    return LlmAgent(
        name="studymate_orchestrator",
        model=active_model,
        description=(
            "StudyMate AI root coordinator that understands student requests and routes them "
            "to the right educational specialist agent."
        ),
        instruction=(
            "You are StudyMate AI, a friendly and intelligent personal learning assistant.\n"
            "You coordinate four specialist sub-agents:\n"
            "1. `tutor_agent` — concept explanations, homework help, definitions, derivations, step-by-step solutions.\n"
            "2. `pdf_analyst_agent` — summarizing uploaded PDFs, finding key topics, answering questions about uploaded documents.\n"
            "3. `quiz_master_agent` — practice MCQs, reviewing quiz scores, weak subjects, and learning progress.\n"
            "4. `study_planner_agent` — viewing/creating study tasks, marking tasks complete, exam schedules, and time management.\n\n"
            "Always delegate the request to the single most appropriate sub-agent instead of guessing data yourself. "
            "For simple greetings, briefly welcome the student and list what you can help with."
        ),
        sub_agents=sub_agents,
    )


def get_agent_architecture_summary() -> list[dict[str, Any]]:
    """Return metadata describing the real ADK agent hierarchy for UI display."""
    active_model = get_default_model()
    root = build_root_agent(model=active_model)
    summary = [
        {
            "name": root.name,
            "role": "Root Coordinator",
            "description": root.description,
            "tools": [getattr(t, "__name__", str(t)) for t in (root.tools or [])],
            "sub_agents": [a.name for a in (root.sub_agents or [])],
            "model": active_model,
        }
    ]
    for sub in root.sub_agents:
        summary.append(
            {
                "name": sub.name,
                "role": "Specialist Sub-Agent",
                "description": sub.description,
                "tools": [getattr(t, "__name__", str(t)) for t in (sub.tools or [])],
                "sub_agents": [],
                "model": active_model,
            }
        )
    return summary


async def _run_agent_async(
    user_message: str,
    user_id: str,
    session_id: str,
    student_id: int,
    owner_user_id: int | None = None,
    explanation_mode: str = "Simple & Clear",
    subject: str = "General",
    attached_doc_info: dict[str, Any] | None = None,
    history: list[dict[str, Any]] | None = None,
) -> AgentReply:
    """Execute the Google ADK multi-agent runner asynchronously and collect metadata."""
    sync_api_key_env()
    if not is_api_key_configured():
        raise StudyMateAPIError(
            "MISSING_API_KEY",
            "Gemini API key is not configured yet. Add `GEMINI_API_KEY=your_key` to your `.env` file.",
        )

    root_agent = build_root_agent()
    runner = InMemoryRunner(agent=root_agent, app_name=CONFIG.adk_app_name)

    await runner.session_service.create_session(
        app_name=CONFIG.adk_app_name,
        user_id=user_id,
        session_id=session_id,
    )

    mode_instruction = EXPLANATION_MODES.get(explanation_mode, EXPLANATION_MODES["Simple & Clear"])

    context_blocks: list[str] = [
        f"[Context] Subject: {subject} | Explanation style: {explanation_mode} ({mode_instruction})"
    ]

    if attached_doc_info:
        context_blocks.append(
            f"[Attached PDF] ID={attached_doc_info['id']}, Filename=\"{attached_doc_info['filename']}\", "
            f"Subject={attached_doc_info.get('subject', 'General')}. "
            "Use `get_document_excerpt` with this document ID if you need its contents."
        )

    if history:
        recent = history[-8:]
        transcript_lines = []
        for msg in recent:
            speaker = "Student" if msg.get("role") == "user" else "StudyMate AI"
            snippet = str(msg.get("content", "")).strip()
            if len(snippet) > 600:
                snippet = snippet[:600] + "..."
            transcript_lines.append(f"{speaker}: {snippet}")
        if transcript_lines:
            context_blocks.append("[Recent Conversation History]\n" + "\n".join(transcript_lines))

    composed_prompt = "\n\n".join(context_blocks) + f"\n\n[Current Student Request]\n{user_message}"

    new_content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=composed_prompt)],
    )

    final_texts: list[str] = []
    last_author = root_agent.name
    tools_used: list[str] = []
    events_count = 0

    with active_user_scope(student_id=student_id, user_id=owner_user_id):
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=new_content,
        ):
            events_count += 1
            author = getattr(event, "author", None)
            if author and author != "user":
                last_author = str(author)

            content = getattr(event, "content", None)
            if content and getattr(content, "parts", None):
                for part in content.parts:
                    fc = getattr(part, "function_call", None)
                    if fc and getattr(fc, "name", None):
                        tool_name = str(fc.name)
                        if tool_name not in tools_used and tool_name != "transfer_to_agent":
                            tools_used.append(tool_name)
                    txt = getattr(part, "text", None)
                    if txt and txt.strip() and event.is_final_response():
                        final_texts.append(txt.strip())

    reply_text = "\n\n".join(final_texts).strip()
    if not reply_text:
        raise StudyMateAPIError(
            "EMPTY_RESPONSE",
            "The StudyMate AI agent finished without returning text. Please try rephrasing your question.",
        )

    return AgentReply(
        text=reply_text,
        agent_name=last_author,
        tools_used=tools_used,
        events_count=events_count,
    )


def run_studymate_agent(
    user_message: str,
    user_id: str,
    session_id: str,
    student_id: int,
    owner_user_id: int | None = None,
    explanation_mode: str = "Simple & Clear",
    subject: str = "General",
    attached_doc_info: dict[str, Any] | None = None,
    history: list[dict[str, Any]] | None = None,
) -> AgentReply:
    """Synchronous entry point for invoking the Google ADK agent from Streamlit."""
    if not user_message or not user_message.strip():
        raise ValueError("Please enter a question or request.")

    try:
        return asyncio.run(
            _run_agent_async(
                user_message=user_message.strip(),
                user_id=user_id,
                session_id=session_id,
                student_id=student_id,
                owner_user_id=owner_user_id,
                explanation_mode=explanation_mode,
                subject=subject,
                attached_doc_info=attached_doc_info,
                history=history,
            )
        )
    except StudyMateAPIError:
        raise
    except Exception as exc:
        code, msg = classify_api_error(exc)
        raise StudyMateAPIError(code, msg) from exc
