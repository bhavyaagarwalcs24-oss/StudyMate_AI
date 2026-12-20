"""About Project, ADK Architecture, Security, and Connectivity Check page."""

from __future__ import annotations

import streamlit as st

from agents.orchestrator import get_agent_architecture_summary
from config import CONFIG, get_default_model
from ui.components import get_gemini_status, render_hero


def render_about() -> None:
    render_hero(
        title="About StudyMate AI",
        subtitle=(
            "A full-stack educational AI platform combining Google Gemini, Google Agent Development Kit (ADK), "
            "Streamlit, SQLite, and PyPDF for personalized tutoring, document intelligence, quizzes, and exam planning."
        ),
        pill=f"VERSION {CONFIG.app_version} • PYTHON 3.12",
    )

    c1, c2 = st.columns([1.2, 1])

    with c1:
        st.markdown("### 🤖 Live Google ADK Multi-Agent Architecture")
        st.caption("Introspected directly from `agents/orchestrator.py` and `agents/sub_agents.py`.")
        try:
            agents_info = get_agent_architecture_summary()
            for info in agents_info:
                with st.container(border=True):
                    st.markdown(f"**{info['name']}** · _{info['role']}_")
                    st.caption(info["description"])
                    tools_txt = ", ".join(f"`{t}`" for t in info["tools"]) if info["tools"] else "_Delegates to sub-agents_"
                    subs = info.get("sub_agents") or []
                    subs_line = f"  \nConnected Sub-Agents: " + ", ".join(f"`{s}`" for s in subs) if subs else ""
                    st.markdown(f"Tools: {tools_txt}{subs_line}  \nModel: `{info['model']}`")
        except Exception as exc:
            st.error(f"Could not inspect ADK agents: {exc}")

    with c2:
        st.markdown("### 🛠️ Technology Stack")
        st.markdown(
            """
            - **Language:** Python 3.12
            - **LLM:** Google Gemini (`google-genai`)
            - **Agent Framework:** Google Agent Development Kit (`google-adk`)
            - **Frontend:** Streamlit + Altair charts
            - **Database:** SQLite (local WAL-mode relational DB)
            - **PDF Engine:** `pypdf` (with empty, scanned, encrypted & invalid PDF detection)
            - **Security:** `python-dotenv` environment configuration + automatic secret redaction
            """
        )

        st.markdown("### 🔌 Test Gemini API Connectivity")
        current_status = get_gemini_status()
        if current_status.get("ok"):
            st.success(current_status["message"])
        elif current_status.get("code") == "MISSING_API_KEY":
            st.warning("No API key detected yet. Configure `.env` to test live Gemini responses.")
        elif current_status.get("code") == "RATE_LIMIT":
            st.warning(current_status["message"])
        else:
            st.error(current_status["message"])

        if st.button("Run Live Connectivity Check", type="primary", use_container_width=True):
            with st.spinner("Testing Gemini API connection..."):
                get_gemini_status(force_refresh=True)
            st.rerun()

    st.markdown("---")
    st.markdown("### 🔐 API Key Configuration & Security")
    st.code(
        f"""# 1. Copy the template file
copy .env.example .env

# 2. Add your Google AI Studio API key in .env
GEMINI_API_KEY=your_real_api_key_here
GEMINI_MODEL={get_default_model()}

# 3. Never commit .env to GitHub (.gitignore excludes it automatically)""",
        language="bash",
    )

    st.markdown(
        """
        **Security Safeguards Built In:**
        - API keys are read strictly from environment variables / `.env` — never hardcoded.
        - Frontend UI and logs never display raw API keys.
        - Error messages automatically redact any key patterns (`AIza...`).
        - All SQL queries use parameterized statements to prevent SQL injection.
        - Uploaded PDFs are validated for size, header signature, encryption, and readable text.
        """
    )
