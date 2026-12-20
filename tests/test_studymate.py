"""Comprehensive automated test suite for StudyMate AI (auth, isolation, DB, PDF, Quiz, Planner, ADK)."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from database.db import db_session, init_db
from database.repositories import (
    ChatRepository,
    DocumentRepository,
    QuizRepository,
    StudentRepository,
    StudyPlannerRepository,
)
from services.analytics_service import (
    build_attempts_dataframe,
    build_subject_performance_df,
    build_task_status_by_subject_df,
    compute_overall_stats,
)
from services.auth_service import (
    authenticate_user,
    clear_authenticated_session,
    hash_password,
    is_authenticated,
    register_user,
    set_authenticated_session,
    verify_password,
)
from services.gemini_service import GeminiService
from services.pdf_service import extract_text_from_pdf
from services.planner_service import generate_study_timetable
from services.quiz_service import grade_quiz_attempt, validate_and_normalize_questions
from utils.error_handlers import classify_api_error, redact_secrets
from utils.validators import extract_json_payload, safe_filename, truncate_for_prompt


def _make_minimal_pdf(text: str | None = None) -> bytes:
    """Build a genuine minimal valid single-page PDF in pure Python for testing."""
    if text is None:
        stream_content = b""
    else:
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_content = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1", errors="ignore")

    objects: list[bytes] = []
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    if text is None:
        objects.append(b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n")
    else:
        objects.append(
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n"
        )
        objects.append(
            f"4 0 obj\n<< /Length {len(stream_content)} >>\nstream\n".encode("ascii")
            + stream_content
            + b"\nendstream\nendobj\n"
        )
        objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(buf)


def _create_test_student(db_path: Path, name: str = "Aarav", email: str = "aarav@example.com") -> dict:
    ok, msg, user = register_user(name, email, "StrongPass@1", "StrongPass@1", db_path=db_path)
    assert ok and user is not None, msg
    return user


class TestAuthenticationAndIsolation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "auth_test.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_password_hashing_uses_bcrypt(self) -> None:
        raw = "SecureStudy@2026"
        hashed = hash_password(raw)
        self.assertNotEqual(raw, hashed)
        self.assertTrue(hashed.startswith("$2"))
        self.assertTrue(verify_password(raw, hashed))
        self.assertFalse(verify_password("WrongPass@2026", hashed))
        self.assertFalse(verify_password(raw, "not-a-valid-hash"))

    def test_register_validations_and_duplicate_prevention(self) -> None:
        # Missing fields / invalid email / weak password / mismatch
        self.assertFalse(register_user("", "a@b.com", "Strong@1", "Strong@1", self.db_path)[0])
        self.assertFalse(register_user("Alice", "bad-email", "Strong@1", "Strong@1", self.db_path)[0])
        self.assertFalse(register_user("Alice", "alice@example.com", "weak", "weak", self.db_path)[0])
        self.assertFalse(register_user("Alice", "alice@example.com", "Strong@1", "Other@1", self.db_path)[0])

        # Valid registration
        ok, _msg, user = register_user("Alice Student", "Alice@Example.com", "Strong@1", "Strong@1", self.db_path)
        self.assertTrue(ok)
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], "alice@example.com")
        self.assertNotIn("password_hash", user)

        # Plain-text password must NEVER be stored in SQLite
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE email = ?", ("alice@example.com",)).fetchone()
            self.assertNotEqual(row["password_hash"], "Strong@1")
            self.assertTrue(str(row["password_hash"]).startswith("$2"))

        # Duplicate email (case-insensitive)
        dup_ok, dup_msg, dup_user = register_user("Alice Two", "alice@example.com", "Strong@2", "Strong@2", self.db_path)
        self.assertFalse(dup_ok)
        self.assertIsNone(dup_user)
        self.assertIn("already exists", dup_msg.lower())

    def test_login_and_logout_session_handling(self) -> None:
        register_user("Bob Learner", "bob@example.com", "BobPass#9", "BobPass#9", self.db_path)

        # Wrong password & unknown email
        self.assertFalse(authenticate_user("bob@example.com", "Wrong#9", self.db_path)[0])
        self.assertFalse(authenticate_user("nobody@example.com", "BobPass#9", self.db_path)[0])
        self.assertFalse(authenticate_user("", "", self.db_path)[0])

        # Valid login (case-insensitive email)
        ok, _msg, user = authenticate_user("BOB@example.com", "BobPass#9", self.db_path)
        self.assertTrue(ok)
        self.assertIsNotNone(user)
        self.assertNotIn("password_hash", user)

        # Session lifecycle
        state: dict = {}
        self.assertFalse(is_authenticated(state))
        set_authenticated_session(state, user)
        self.assertTrue(is_authenticated(state))
        state["active_chat_session_id"] = 42
        state["selected_pdf_id"] = 7
        state["last_quiz_result"] = {"score": 5}
        state["q_1_0"] = 2

        clear_authenticated_session(state)
        self.assertFalse(is_authenticated(state))
        self.assertNotIn("auth_user", state)
        self.assertNotIn("active_chat_session_id", state)
        self.assertNotIn("selected_pdf_id", state)
        self.assertNotIn("last_quiz_result", state)
        self.assertNotIn("q_1_0", state)

    def test_strict_per_user_data_isolation(self) -> None:
        alice = _create_test_student(self.db_path, "Alice", "alice@iso.com")
        bob = _create_test_student(self.db_path, "Bob", "bob@iso.com")

        chat_repo = ChatRepository(self.db_path)
        doc_repo = DocumentRepository(self.db_path)
        quiz_repo = QuizRepository(self.db_path)
        plan_repo = StudyPlannerRepository(self.db_path)

        # Alice creates private chat, PDF, quiz + attempt, and study plan + task
        a_chat = chat_repo.create_session(alice["student_id"], "Alice Private Chat", "Physics", user_id=alice["user_id"])
        chat_repo.add_message(a_chat, "user", "Alice secret question", student_id=alice["student_id"])
        a_doc = doc_repo.save_document(
            alice["student_id"], "alice.pdf", "hash_a", 200, 1, "Alice secret notes", "Physics", user_id=alice["user_id"]
        )
        a_quiz = quiz_repo.create_quiz(
            alice["student_id"],
            "Alice Quiz",
            "Physics",
            "topic",
            "Optics",
            "Easy",
            [{"question": "Q?", "options": ["A", "B", "C", "D"], "correct_index": 0, "explanation": "ok"}],
            user_id=alice["user_id"],
        )
        quiz_repo.record_attempt(
            a_quiz, alice["student_id"], "Physics", "Easy", 1, 1, [], 10, user_id=alice["user_id"]
        )
        a_task = plan_repo.add_single_task(
            alice["student_id"], "Physics", "Alice Optics", date.today().isoformat(), 1.0, "High", user_id=alice["user_id"]
        )

        # Bob must see ZERO of Alice's data and cannot read/modify/delete Alice's IDs
        self.assertEqual(chat_repo.list_sessions(bob["student_id"]), [])
        self.assertIsNone(chat_repo.get_session(a_chat, student_id=bob["student_id"]))
        self.assertEqual(chat_repo.get_messages(a_chat, student_id=bob["student_id"]), [])
        self.assertFalse(chat_repo.delete_session(a_chat, student_id=bob["student_id"]))
        with self.assertRaises(PermissionError):
            chat_repo.add_message(a_chat, "user", "Intrusion", student_id=bob["student_id"])

        self.assertEqual(doc_repo.list_documents(bob["student_id"]), [])
        self.assertIsNone(doc_repo.get_document(a_doc, student_id=bob["student_id"]))
        self.assertFalse(doc_repo.delete_document(a_doc, student_id=bob["student_id"]))

        self.assertEqual(quiz_repo.list_quizzes(bob["student_id"]), [])
        self.assertEqual(quiz_repo.list_attempts(bob["student_id"]), [])
        self.assertIsNone(quiz_repo.get_quiz_with_questions(a_quiz, student_id=bob["student_id"]))
        with self.assertRaises(PermissionError):
            quiz_repo.record_attempt(a_quiz, bob["student_id"], "Physics", "Easy", 1, 1, [], 5, user_id=bob["user_id"])

        self.assertEqual(plan_repo.list_tasks(bob["student_id"]), [])
        self.assertFalse(plan_repo.set_task_completed(a_task, True, student_id=bob["student_id"]))
        self.assertFalse(plan_repo.delete_task(a_task, student_id=bob["student_id"]))

        # Confirm Alice's records are completely intact
        self.assertEqual(len(chat_repo.get_messages(a_chat, student_id=alice["student_id"])), 1)
        self.assertIsNotNone(doc_repo.get_document(a_doc, student_id=alice["student_id"]))
        self.assertEqual(len(quiz_repo.list_attempts(alice["student_id"])), 1)
        self.assertEqual(len(plan_repo.list_tasks(alice["student_id"])), 1)

    def test_legacy_pre_auth_db_migration_preserves_data(self) -> None:
        legacy_path = Path(self.tmpdir.name) / "legacy.db"
        conn = sqlite3.connect(str(legacy_path))
        conn.executescript(
            """
            CREATE TABLE students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                grade_level TEXT DEFAULT 'Undergraduate',
                primary_goal TEXT DEFAULT 'Exam Preparation',
                daily_study_hours REAL DEFAULT 3.0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE study_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER,
                student_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                exam_date TEXT DEFAULT '',
                scheduled_date TEXT NOT NULL,
                duration_hours REAL NOT NULL DEFAULT 1.0,
                priority TEXT NOT NULL DEFAULT 'Medium',
                notes TEXT DEFAULT '',
                is_completed INTEGER NOT NULL DEFAULT 0,
                completed_at TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            INSERT INTO students (name) VALUES ('Legacy Student');
            INSERT INTO study_tasks (student_id, subject, topic, scheduled_date) VALUES (1, 'Math', 'Old Task', '2026-12-20');
            """
        )
        conn.commit()
        conn.close()

        # Run migration
        init_db(legacy_path)
        new_user = _create_test_student(legacy_path, "Fresh User", "fresh@example.com")

        # Legacy student and task must still exist, but new user cannot see them
        with db_session(legacy_path) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM students").fetchone()[0], 2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM study_tasks WHERE topic='Old Task'").fetchone()[0], 1)
        self.assertEqual(StudyPlannerRepository(legacy_path).list_tasks(new_user["student_id"]), [])


class TestDatabaseAndRepositories(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_studymate.db"
        init_db(self.db_path)
        self.user = _create_test_student(self.db_path, "Student", "student@example.com")
        self.student_id = self.user["student_id"]
        self.user_id = self.user["user_id"]

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_student_crud(self) -> None:
        repo = StudentRepository(self.db_path)
        student = repo.get_student_by_user_id(self.user_id)
        self.assertEqual(student["name"], "Student")
        updated = repo.update_student(
            self.student_id, "Aarav", "Postgraduate", "Crack GATE", 4.5, user_id=self.user_id
        )
        self.assertEqual(updated["name"], "Aarav")
        self.assertEqual(updated["daily_study_hours"], 4.5)

    def test_chat_crud(self) -> None:
        repo = ChatRepository(self.db_path)
        sid = repo.create_session(self.student_id, "Physics Doubts", "Physics", user_id=self.user_id)
        repo.add_message(sid, "user", "What is momentum?", student_id=self.student_id)
        repo.add_message(
            sid, "assistant", "Momentum is mass times velocity.", "tutor_agent", ["get_student_profile"], student_id=self.student_id
        )
        msgs = repo.get_messages(sid, student_id=self.student_id)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[1]["agent_name"], "tutor_agent")
        self.assertEqual(msgs[1]["tools_used"], ["get_student_profile"])
        repo.clear_messages(sid, student_id=self.student_id)
        self.assertEqual(len(repo.get_messages(sid, student_id=self.student_id)), 0)
        repo.delete_session(sid, student_id=self.student_id)
        self.assertIsNone(repo.get_session(sid, student_id=self.student_id))

    def test_document_crud_and_dedup(self) -> None:
        repo = DocumentRepository(self.db_path)
        doc_id = repo.save_document(
            self.student_id, "notes.pdf", "abc123hash", 500, 2, "Hello study notes", "Biology", user_id=self.user_id
        )
        doc_id_2 = repo.save_document(
            self.student_id, "notes_v2.pdf", "abc123hash", 500, 2, "Hello study notes", "Biology", user_id=self.user_id
        )
        self.assertEqual(doc_id, doc_id_2)
        repo.update_summaries(doc_id, "Short", "Detailed", ["Cells", "DNA"], "Notes", student_id=self.student_id)
        doc = repo.get_document(doc_id, student_id=self.student_id)
        self.assertEqual(doc["status"], "summarized")
        self.assertEqual(doc["important_topics"], ["Cells", "DNA"])
        repo.delete_document(doc_id, student_id=self.student_id)
        self.assertIsNone(repo.get_document(doc_id, student_id=self.student_id))

    def test_quiz_and_analytics(self) -> None:
        repo = QuizRepository(self.db_path)
        questions = [
            {
                "question": "What is 2 + 2?",
                "options": ["3", "4", "5", "6"],
                "correct_index": 1,
                "explanation": "Basic addition.",
            },
            {
                "question": "Capital of France?",
                "options": ["Berlin", "Madrid", "Paris", "Rome"],
                "correct_index": 2,
                "explanation": "Paris is the capital.",
            },
        ]
        qid = repo.create_quiz(
            self.student_id, "Sample Quiz", "General", "topic", "Basics", "Easy", questions, user_id=self.user_id
        )
        loaded = repo.get_quiz_with_questions(qid, student_id=self.student_id)
        self.assertEqual(len(loaded["questions"]), 2)
        graded = grade_quiz_attempt(loaded["questions"], [1, 0])
        self.assertEqual(graded["score"], 1)
        self.assertEqual(graded["percentage"], 50.0)
        repo.record_attempt(
            qid, self.student_id, "General", "Easy", graded["score"], 2, graded["answers"], 35, user_id=self.user_id
        )
        attempts = repo.list_attempts(self.student_id)
        self.assertEqual(len(attempts), 1)
        stats = compute_overall_stats(attempts, [], [], [])
        self.assertEqual(stats["avg_score"], 50.0)
        self.assertFalse(build_attempts_dataframe(attempts).empty)
        self.assertFalse(build_subject_performance_df(attempts).empty)

    def test_planner_crud(self) -> None:
        repo = StudyPlannerRepository(self.db_path)
        tasks, start_dt, end_dt = generate_study_timetable(
            [
                {
                    "subject": "Math",
                    "topics": "Limits, Derivatives, Integrals",
                    "exam_date": date.today() + timedelta(days=5),
                    "priority": "High",
                },
                {
                    "subject": "Physics",
                    "topics": "Kinematics, Optics",
                    "exam_date": date.today() + timedelta(days=8),
                    "priority": "Medium",
                },
            ],
            daily_hours=3.0,
        )
        self.assertTrue(len(tasks) >= 5)
        plan_id = repo.create_plan(
            self.student_id,
            "Midterm Plan",
            "Score 90%+",
            3.0,
            start_dt.isoformat(),
            end_dt.isoformat(),
            tasks,
            user_id=self.user_id,
        )
        listed = repo.list_tasks(self.student_id, plan_id=plan_id)
        self.assertEqual(len(listed), len(tasks))
        self.assertTrue(repo.set_task_completed(listed[0]["id"], True, student_id=self.student_id))
        task_df = build_task_status_by_subject_df(repo.list_tasks(self.student_id, plan_id=plan_id))
        self.assertFalse(task_df.empty)


class TestPDFProcessing(unittest.TestCase):
    def test_valid_pdf_extraction(self) -> None:
        pdf_bytes = _make_minimal_pdf("Photosynthesis is the process by which green plants convert sunlight into chemical energy.")
        res = extract_text_from_pdf(pdf_bytes, "biology_notes.pdf")
        self.assertTrue(res.success, msg=res.message)
        self.assertEqual(res.status, "ok")
        self.assertIn("Photosynthesis", res.extracted_text)

    def test_empty_upload(self) -> None:
        res = extract_text_from_pdf(b"", "empty.pdf")
        self.assertFalse(res.success)
        self.assertEqual(res.status, "empty")

    def test_invalid_pdf_header(self) -> None:
        res = extract_text_from_pdf(b"This is just plain text not a PDF", "fake.pdf")
        self.assertFalse(res.success)
        self.assertEqual(res.status, "invalid")

    def test_scanned_image_only_pdf(self) -> None:
        pdf_bytes = _make_minimal_pdf(text=None)
        res = extract_text_from_pdf(pdf_bytes, "scanned.pdf")
        self.assertFalse(res.success)
        self.assertEqual(res.status, "scanned")


class TestValidatorsAndQuizParsing(unittest.TestCase):
    def test_json_extraction_variants(self) -> None:
        fenced = "Sure! Here is your JSON:\n```json\n{\"questions\": [{\"question\": \"Q?\", \"options\": [\"a\",\"b\",\"c\",\"d\"], \"correct_index\": 2, \"explanation\": \"e\"}]}\n```"
        data = extract_json_payload(fenced)
        normalized = validate_and_normalize_questions(data)
        self.assertEqual(len(normalized), 1)
        self.assertEqual(normalized[0]["correct_index"], 2)

    def test_letter_answer_normalization(self) -> None:
        payload = {"questions": [{"question": "Q?", "options": ["A1", "B1", "C1", "D1"], "correct_answer": "D", "explanation": "ok"}]}
        normalized = validate_and_normalize_questions(payload)
        self.assertEqual(normalized[0]["correct_index"], 3)

    def test_truncate_and_filename(self) -> None:
        out, truncated = truncate_for_prompt("Line\n" * 100, max_chars=50)
        self.assertTrue(truncated)
        self.assertLessEqual(len(out), 50)
        self.assertEqual(safe_filename("../../secret/notes?.pdf"), "notes_.pdf")

    def test_secret_redaction_and_error_classification(self) -> None:
        fake_key = "AIzaSyFakeSecretKey1234567890ABCDEFG"
        scrubbed = redact_secrets(f"Request failed using key {fake_key}")
        self.assertNotIn(fake_key, scrubbed)
        self.assertIn("[REDACTED_API_KEY]", scrubbed)
        code, _ = classify_api_error(RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded"))
        self.assertEqual(code, "RATE_LIMIT")
        code_perm, _ = classify_api_error(RuntimeError("403 PERMISSION_DENIED API has not been used"))
        self.assertEqual(code_perm, "PERMISSION_DENIED")
        code_net, _ = classify_api_error(RuntimeError("Connection timeout while reaching API"))
        self.assertEqual(code_net, "NETWORK_ERROR")


class TestGeminiConfigAndConnectivity(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_env = {
            k: os.environ.get(k)
            for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL")
        }

    def tearDown(self) -> None:
        for k, v in self._orig_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_reload_env_clears_stale_google_api_key_and_refreshes_model(self) -> None:
        import config
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as td:
            fake_env = Path(td) / ".env"
            fake_env.write_text("GEMINI_API_KEY=NewKeyValue1234567890\nGEMINI_MODEL=gemini-2.5-pro\n", encoding="utf-8")
            os.environ["GOOGLE_API_KEY"] = "StaleOldKey1234567890"
            os.environ["GEMINI_API_KEY"] = "StaleOldKey1234567890"
            os.environ["GEMINI_MODEL"] = "gemini-old"

            svc = GeminiService()
            with patch.object(config, "ENV_PATH", fake_env):
                loaded = config.reload_env()

            self.assertTrue(loaded)
            self.assertEqual(config.get_gemini_api_key(), "NewKeyValue1234567890")
            self.assertIsNone(os.environ.get("GOOGLE_API_KEY"))
            self.assertEqual(svc.model, "gemini-2.5-pro")

    def test_config_fingerprint_changes_without_exposing_key(self) -> None:
        import config

        os.environ["GEMINI_API_KEY"] = "SecretKeyAlpha1234567890"
        os.environ.pop("GOOGLE_API_KEY", None)
        os.environ["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
        fp1 = config.get_config_fingerprint()
        self.assertNotIn("SecretKeyAlpha", fp1)

        os.environ["GEMINI_API_KEY"] = "SecretKeyBeta1234567890"
        fp2 = config.get_config_fingerprint()
        self.assertNotEqual(fp1, fp2)

    def test_check_connectivity_detailed_reports_missing_and_invalid_key(self) -> None:
        from unittest.mock import patch
        from utils.error_handlers import StudyMateAPIError

        os.environ.pop("GEMINI_API_KEY", None)
        os.environ.pop("GOOGLE_API_KEY", None)
        missing = GeminiService().check_connectivity_detailed()
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["code"], "MISSING_API_KEY")

        os.environ["GEMINI_API_KEY"] = "BadKeyTestValue1234567890"
        with patch.object(
            GeminiService,
            "generate_text",
            side_effect=StudyMateAPIError("INVALID_API_KEY", "Invalid key message"),
        ):
            invalid = GeminiService().check_connectivity_detailed()
        self.assertFalse(invalid["ok"])
        self.assertEqual(invalid["code"], "INVALID_API_KEY")
        self.assertNotIn("BadKeyTestValue", invalid["message"])


class TestADKAgentsAndTools(unittest.TestCase):
    def test_adk_agent_hierarchy_and_tools_scoped(self) -> None:
        from agents.orchestrator import build_root_agent, get_agent_architecture_summary
        from agents.tools import (
            active_user_scope,
            get_student_performance_summary,
            get_upcoming_study_tasks,
            list_uploaded_documents,
        )

        os.environ["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
        svc = GeminiService()
        self.assertEqual(svc.model, "gemini-3.5-flash-lite")

        root = build_root_agent()
        self.assertEqual(root.name, "studymate_orchestrator")
        self.assertEqual(root.model, "gemini-3.5-flash-lite")
        sub_names = {a.name for a in root.sub_agents}
        self.assertEqual(
            sub_names,
            {"tutor_agent", "pdf_analyst_agent", "quiz_master_agent", "study_planner_agent"},
        )
        for sub in root.sub_agents:
            self.assertEqual(sub.model, "gemini-3.5-flash-lite", f"{sub.name} did not use centralized model")
        arch = get_agent_architecture_summary()
        self.assertEqual(len(arch), 5)

        # Tools MUST refuse unauthenticated calls
        with self.assertRaises(PermissionError):
            list_uploaded_documents()

        # Inside authenticated scope, tools return clean scoped structures
        with active_user_scope(student_id=999999, user_id=999999):
            self.assertEqual(list_uploaded_documents()["count"], 0)
            self.assertIn("overall_stats", get_student_performance_summary())
            self.assertEqual(get_upcoming_study_tasks()["count"], 0)

    def test_gemini_connectivity_probe_handles_missing_key_gracefully(self) -> None:
        ok, msg = GeminiService().check_connectivity()
        self.assertIsInstance(ok, bool)
        self.assertIsInstance(msg, str)
        if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
            self.assertFalse(ok)
            self.assertIn("API key", msg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
