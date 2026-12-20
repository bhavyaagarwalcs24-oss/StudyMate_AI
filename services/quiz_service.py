"""MCQ generation, strict response validation, and automatic quiz scoring."""

from __future__ import annotations

from typing import Any

from config import CONFIG
from services.gemini_service import GeminiService
from utils.error_handlers import StudyMateAPIError
from utils.validators import extract_json_payload, sanitize_text, truncate_for_prompt


def validate_and_normalize_questions(raw_payload: Any) -> list[dict[str, Any]]:
    """Validate and normalize MCQ items returned by Gemini.

    Each returned item strictly has:
    - question: str
    - options: list[str] of length 4
    - correct_index: int in 0..3
    - explanation: str
    """
    if isinstance(raw_payload, dict):
        candidates = raw_payload.get("questions", [])
    elif isinstance(raw_payload, list):
        candidates = raw_payload
    else:
        raise ValueError("Expected a JSON object with a 'questions' list.")

    if not isinstance(candidates, list) or not candidates:
        raise ValueError("No questions were found in the AI response.")

    normalized: list[dict[str, Any]] = []
    letter_map = {"A": 0, "B": 1, "C": 2, "D": 3}

    for item in candidates:
        if not isinstance(item, dict):
            continue
        question = sanitize_text(str(item.get("question", "")), 1000)
        options_raw = item.get("options", [])
        if not question or not isinstance(options_raw, list) or len(options_raw) != 4:
            continue
        options = [sanitize_text(str(opt), 350) for opt in options_raw]
        if any(not opt for opt in options):
            continue

        correct_idx = item.get("correct_index")
        if correct_idx is None:
            correct_idx = item.get("correct_answer")

        resolved_idx: int | None = None
        if isinstance(correct_idx, int) and 0 <= correct_idx <= 3:
            resolved_idx = correct_idx
        elif isinstance(correct_idx, str):
            stripped = correct_idx.strip().upper()
            if stripped in ("0", "1", "2", "3"):
                resolved_idx = int(stripped)
            elif stripped in letter_map:
                resolved_idx = letter_map[stripped]
            else:
                for idx, opt in enumerate(options):
                    if opt.strip().lower() == correct_idx.strip().lower():
                        resolved_idx = idx
                        break

        if resolved_idx is None:
            continue

        explanation = sanitize_text(
            str(item.get("explanation", "Review the core concept for this topic.")),
            1000,
        )

        normalized.append(
            {
                "question": question,
                "options": options,
                "correct_index": resolved_idx,
                "explanation": explanation,
            }
        )

    if not normalized:
        raise ValueError("AI output did not contain any valid 4-option MCQs.")

    return normalized


def grade_quiz_attempt(
    questions: list[dict[str, Any]],
    selected_indices: list[int | None],
) -> dict[str, Any]:
    """Automatically grade a student's quiz attempt."""
    total = len(questions)
    correct_count = 0
    detailed_answers: list[dict[str, Any]] = []

    for idx, q in enumerate(questions):
        correct_idx = int(q["correct_option_index"] if "correct_option_index" in q else q["correct_index"])
        selected_idx = selected_indices[idx] if idx < len(selected_indices) else None
        is_correct = selected_idx is not None and int(selected_idx) == correct_idx
        if is_correct:
            correct_count += 1

        options = q["options"]
        q_text = q["question_text"] if "question_text" in q else q["question"]

        detailed_answers.append(
            {
                "question_index": idx,
                "question": q_text,
                "options": options,
                "selected_index": selected_idx,
                "selected_text": options[selected_idx] if selected_idx is not None and 0 <= selected_idx < len(options) else "Not Answered",
                "correct_index": correct_idx,
                "correct_text": options[correct_idx],
                "is_correct": is_correct,
                "explanation": q.get("explanation", ""),
            }
        )

    percentage = round((correct_count / total) * 100.0, 2) if total > 0 else 0.0
    if percentage >= 85:
        grade_label = "Excellent"
    elif percentage >= 70:
        grade_label = "Good"
    elif percentage >= 50:
        grade_label = "Fair — Review Weak Areas"
    else:
        grade_label = "Needs More Practice"

    return {
        "score": correct_count,
        "total_questions": total,
        "percentage": percentage,
        "grade_label": grade_label,
        "answers": detailed_answers,
    }


class QuizService:
    """Generates MCQs from topics or PDF text using Gemini."""

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini = gemini_service or GeminiService()

    def generate_from_topic(
        self,
        topic: str,
        subject: str = "General",
        num_questions: int = 5,
        difficulty: str = "Medium",
    ) -> list[dict[str, Any]]:
        clean_topic = sanitize_text(topic, 500)
        if not clean_topic:
            raise ValueError("Please enter a topic to generate MCQs.")
        count = max(1, min(15, int(num_questions)))

        prompt = f"""Create exactly {count} multiple-choice questions (MCQs) on the topic: "{clean_topic}".
Subject: {subject}
Difficulty level: {difficulty}

Requirements:
- Each question must test genuine understanding, not trivia.
- Every question MUST have exactly 4 distinct options.
- Only one option is correct.
- Include a clear, concise explanation in simple English for why the correct answer is right.
- Vary the correct_index (0, 1, 2, 3) across questions so answers are not always the same option.

Return ONLY valid JSON with this exact format:
{{
  "questions": [
    {{
      "question": "Question text?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_index": 0,
      "explanation": "Why Option A is correct in simple English."
    }}
  ]
}}"""
        raw = self.gemini.generate_text(
            prompt=prompt,
            system_instruction="You are an academic exam-setter. Return strictly valid JSON only.",
            temperature=0.45,
            json_mode=True,
        )
        try:
            payload = extract_json_payload(raw)
            return validate_and_normalize_questions(payload)
        except ValueError as exc:
            raise StudyMateAPIError("PARSE_ERROR", f"Could not parse generated MCQs: {exc}") from exc

    def generate_from_text(
        self,
        document_text: str,
        source_name: str,
        subject: str = "General",
        num_questions: int = 5,
        difficulty: str = "Medium",
    ) -> list[dict[str, Any]]:
        excerpt, _ = truncate_for_prompt(document_text, CONFIG.max_context_chars)
        if len(excerpt) < 40:
            raise ValueError("The selected document does not contain enough text to generate MCQs.")
        count = max(1, min(15, int(num_questions)))

        prompt = f"""Based ONLY on the study material below from "{source_name}" (Subject: {subject}), generate exactly {count} multiple-choice questions (MCQs).
Difficulty level: {difficulty}

Requirements:
- Questions must be grounded directly in facts/concepts present in the provided text.
- Every question MUST have exactly 4 distinct options.
- Only one option is correct.
- Include a clear explanation in simple English referencing the concept from the material.
- Vary correct_index (0, 1, 2, 3) across questions.

Return ONLY valid JSON with this exact format:
{{
  "questions": [
    {{
      "question": "Question text?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_index": 2,
      "explanation": "Clear explanation."
    }}
  ]
}}

Study material:
\"\"\"
{excerpt}
\"\"\"
"""
        raw = self.gemini.generate_text(
            prompt=prompt,
            system_instruction="You are an academic exam-setter. Return strictly valid JSON only.",
            temperature=0.35,
            json_mode=True,
        )
        try:
            payload = extract_json_payload(raw)
            return validate_and_normalize_questions(payload)
        except ValueError as exc:
            raise StudyMateAPIError("PARSE_ERROR", f"Could not parse generated MCQs: {exc}") from exc
