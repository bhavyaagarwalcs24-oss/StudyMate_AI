# 🎓 StudyMate AI — AI-Powered Personal Learning Assistant

StudyMate AI is a full-stack educational web application built with **Python 3.12**, **Google Gemini API**, **Google Agent Development Kit (ADK)**, **Streamlit**, **SQLite**, and **pypdf**.

It acts as a personal AI tutor that helps students understand difficult concepts in simple English, summarize PDF study notes, generate and auto-grade MCQ quizzes, build personalized exam timetables, and track learning progress with interactive analytics.

---

## ✨ Key Features

### 1. 🤖 AI Study Chat (Google ADK Multi-Agent Tutor)
- Powered by a real **Google ADK multi-agent hierarchy** (`studymate_orchestrator` delegating to 4 specialist sub-agents):
  - **`tutor_agent`** — Explains academic concepts across any subject in simple English. Supports *Simple & Clear*, *Short Summary*, *Detailed Explanation*, and *Step-by-Step Solution* modes.
  - **`pdf_analyst_agent`** — Lists and inspects uploaded PDFs via real SQLite tools (`list_uploaded_documents`, `get_document_excerpt`).
  - **`quiz_master_agent`** — Creates quick practice MCQs in chat and reviews real quiz performance (`get_student_performance_summary`, `list_recent_quizzes`).
  - **`study_planner_agent`** — Reads scheduled study tasks, adds new tasks, and marks tasks complete directly inside SQLite (`get_upcoming_study_tasks`, `add_study_task`, `mark_study_task_done`).
- Persistent multi-session chat history stored in SQLite.
- Optional PDF attachment selector so the PDF Analyst agent can inspect your notes directly.
- Displays attribution badges showing which ADK agent and tool(s) handled each response.

### 2. 📄 PDF Summarizer & Revision Notes
- Upload PDF study materials (default limit: 15 MB, configurable via `MAX_PDF_SIZE_MB`).
- Extracts text with **`pypdf`** and gracefully handles:
  - Empty (0-byte or 0-page) files
  - Scanned / image-only PDFs (prompts user to apply OCR)
  - Encrypted / password-protected PDFs
  - Invalid / corrupted non-PDF files
  - Oversized PDFs
- Generates via Gemini:
  - Short Summary
  - Detailed Markdown Summary
  - Important Exam Topics (tag cloud)
  - Structured Revision Notes (downloadable as `.md`)
- Document deduplication using SHA-256 hashing; library supports reloading and deletion.

### 3. 📝 MCQ Generator & Interactive Quiz
- Generate 3–15 MCQs from either a **custom topic** or an **uploaded PDF**.
- Supports **Easy**, **Medium**, and **Hard** difficulty levels.
- Every question includes 4 distinct options, validated correct answer index, and explanation.
- Interactive quiz form with automatic scoring, grade label, and color-coded answer review.
- Every quiz attempt is persisted in SQLite for progress tracking and retakes.

### 4. 📅 Smart Study Planner
- Enter subjects, comma-separated topics, exam dates, priorities (*High / Medium / Low*), daily study hours, and study goals.
- Deadline-aware timetable generator automatically distributes sessions across calendar days before each exam date and optionally adds a revision & MCQ practice session.
- Optional **Gemini Study Strategy** enrichment for personalized prioritization and active-recall tips when an API key is configured.
- Full SQLite persistence with inline **Mark Complete / Undo**, filtering, quick-add single task, and delete controls.

### 5. 📊 Performance Tracker
- Real-time KPI cards: Average Score, Best Score, Tasks Completed, Study Hours Done.
- Interactive **Altair & Streamlit charts**:
  - Quiz Score Trend line chart
  - Subject-Wise Average Accuracy bar chart
  - Study Tasks by Subject stacked bar chart (Completed vs Pending)
  - Accuracy by Difficulty chart
- Subject filter, full attempt history table, and one-click **CSV Export**.

### 6. 🔐 Secure Login, Signup & Per-User Data Isolation
- Modern educational SaaS **Login & Create Account** screens with indigo/blue/teal branding and live **Show/Hide Password** toggles.
- Passwords hashed with **bcrypt** (unique salt per user, cost factor 12) — plain-text passwords are never stored.
- Strict signup validation: required fields, email format, password complexity (8+ chars, uppercase, lowercase, number, symbol), matching confirmation, and case-insensitive duplicate email prevention.
- Unauthenticated visitors cannot access the Dashboard or any study feature; all queries and Google ADK agent tools are strictly scoped to the logged-in user's `user_id` / `student_id`.
- **Logout** clears authentication state and all user-scoped session keys safely.

---

## 🏗️ Project Structure

```text
StudyMate_AI/
├── app.py                        # Streamlit entry point & sidebar navigation
├── config.py                     # Env loading, constants, model settings, paths
├── requirements.txt              # Project dependencies
├── .env.example                  # Safe environment variable template
├── .gitignore                    # Excludes .env, SQLite DB, uploads, .venv
├── README.md                     # Documentation
├── database/
│   ├── __init__.py
│   ├── db.py                     # SQLite WAL connection & schema initialization
│   └── repositories.py           # CRUD repositories (students, chat, docs, quizzes, plans)
├── utils/
│   ├── __init__.py
│   ├── validators.py             # Input sanitization, truncation, JSON extraction
│   └── error_handlers.py         # Secret redaction & safe API error classification
├── services/
│   ├── __init__.py
│   ├── pdf_service.py            # PDF extraction & edge-case validation
│   ├── auth_service.py           # bcrypt hashing, signup/login validation & session helpers
│   ├── gemini_service.py         # Direct google-genai wrapper & connectivity check
│   ├── quiz_service.py           # MCQ generation, normalization, auto-grading
│   ├── planner_service.py        # Exam-date-aware timetable algorithm
│   └── analytics_service.py      # KPI & DataFrame aggregation helpers
├── agents/
│   ├── __init__.py
│   ├── tools.py                  # ADK tool functions connected to SQLite
│   ├── sub_agents.py             # Specialized ADK sub-agents
│   └── orchestrator.py           # Root ADK coordinator & Streamlit sync runner bridge
├── ui/
│   ├── __init__.py
│   ├── styles.py                 # Educational theme CSS
│   ├── components.py             # Reusable hero, KPI, feature card & badge widgets
│   └── pages/
│       ├── __init__.py
│       ├── auth.py               # Login & Create Account screens
│       ├── dashboard.py
│       ├── ai_chat.py
│       ├── pdf_summarizer.py
│       ├── mcq_generator.py
│       ├── study_planner.py
│       ├── performance_tracker.py
│       └── about.py
└── tests/
    └── test_studymate.py         # Automated unittest suite
```

---

## ⚙️ Installation & Setup (Local)

### Prerequisites
- **Python 3.12** installed
- A free **Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/app/apikey)

### Step 1: Open the Project Folder & Activate Virtual Environment

**Windows (PowerShell):**
```powershell
cd path\to\StudyMate_AI
.\.venv\Scripts\Activate.ps1
```

If `.venv` does not exist yet:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
cd path/to/StudyMate_AI
python3.12 -m venv .venv
source .venv/bin/activate
```

### Step 2: Install Dependencies
```powershell
python -m pip install -r requirements.txt
```

### Step 3: Configure Your Gemini API Key (`.env`)
Copy `.env.example` to `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` and add your real API key:
```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

> **Security Note:** Never commit `.env` to GitHub or share your API key. `.gitignore` already excludes `.env` and local `data/` files. StudyMate AI also automatically redacts API key patterns from error messages.

### Step 4: Run the Application
```powershell
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

### Step 5: Verify Gemini Connectivity
Navigate to **About Project → Run Live Connectivity Check** to confirm your API key works cleanly.

---

## 🧪 Running Tests

```powershell
# Syntax check all Python files
python -m compileall -q app.py config.py database utils services agents ui tests

# Run automated unit tests
python -m unittest tests/test_studymate.py -v
```

### Testing Status Summary

| Component | Status | Notes |
| --- | --- | --- |
| Python syntax check (`compileall`) | ✅ Passed | Zero syntax errors across all modules |
| SQLite schema & CRUD repositories | ✅ Passed | Students, chat, PDF dedup, quizzes, study plans tested |
| PDF extraction (valid, empty, invalid, scanned) | ✅ Passed | Verified all 4 PDF edge cases via `tests/test_studymate.py` |
| MCQ JSON validation & auto-grading | ✅ Passed | Verified fenced JSON, letter answers, scoring & explanations |
| Smart Study Planner scheduling & persistence | ✅ Passed | Verified timetable packing, exam dates, completion toggle |
| Performance analytics & DataFrame builders | ✅ Passed | Verified KPI stats and Altair/pandas chart DataFrames |
| Google ADK multi-agent hierarchy & tool wiring | ✅ Passed | Root coordinator + 4 sub-agents + real SQLite tools verified |
| Streamlit UI (all 7 pages, empty & populated DB) | ✅ Passed | Rendered via `AppTest` with zero exceptions |
| Streamlit HTTP server health check | ✅ Passed | `/_stcore/health` returned `200 ok` |
| Secret redaction & error classification | ✅ Passed | Redacts `AIza...` keys and classifies 429/invalid/missing key |
| Live Gemini API calls (chat / summary / MCQ gen) | ⏳ Pending API Key | No `GEMINI_API_KEY` found in environment or `.env` yet; probe fails gracefully |

---

## ☁️ Deployment Guide

### Option A: Streamlit Community Cloud (Recommended, Free Tier)
1. Push this repository to GitHub (**verify `.env` and `data/` are NOT committed**).
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your repo, branch, and set **Main file path** to `app.py`.
4. Open **Advanced settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your_actual_gemini_api_key_here"
   GEMINI_MODEL = "gemini-3.5-flash-lite"
   ```
5. Click **Deploy**.
   *(Note: Streamlit Community Cloud uses an ephemeral filesystem, so local SQLite data resets when the container restarts. For persistent multi-user cloud storage, switch `database/db.py` to Postgres/Supabase.)*

### Option B: Docker / Render / Railway / Fly.io
Example `Dockerfile`:
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```
Set `GEMINI_API_KEY` and `GEMINI_MODEL` in your host's environment variables dashboard (never bake keys into the Docker image).

---

## 🔐 Authentication Setup & Usage
StudyMate AI uses local SQLite authentication (`users` table linked to per-user `students` profiles):
1. Launch the app (`streamlit run app.py`) — you will land on the **Login** screen.
2. Click **✨ Create Account**, enter your full name, email, and a strong password (8+ chars with uppercase, lowercase, number, and symbol).
3. Log in with your new account to access your private Dashboard, AI Study Chat, PDFs, Quizzes, Study Plans, and Performance Tracker.
4. Click **🚪 Logout** in the sidebar to end your session safely and clear all user-specific session data.

*(No default or hardcoded user accounts exist. Any legacy pre-authentication student rows in an existing `studymate.db` are preserved safely with `user_id = NULL` and are never exposed to newly registered accounts.)*

---

## 🔐 Security Highlights
- Reads API keys strictly from environment variables / `.env`.
- Zero hardcoded keys, dummy users, or dummy fallback AI responses.
- Passwords hashed with `bcrypt` (`gensalt(rounds=12)`); plain-text passwords are never stored or logged.
- Per-user data isolation enforced in both SQLite repositories and Google ADK tool context.
- Automatic secret redaction (`AIza...`) in error messages.
- Parameterized SQLite queries throughout to prevent SQL injection.
- Strict PDF header, size, encryption, and text checks before processing.

---

## 📄 License
Educational project built for personal learning and academic demonstration.
