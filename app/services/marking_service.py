import re
from decimal import Decimal
from typing import Any

from app.models.quiz import Question


def normalize_text_answer(value: str) -> str:
    """Lowercase, trim, and collapse repeated spaces for fair fill-blank marking."""
    return re.sub(r"\s+", " ", value.strip().lower())


def grade_question_answer(
    question: Question,
    submitted_answer: Any,
) -> tuple[bool, Decimal]:
    """Automatically grade one objective question on the server."""
    max_points = Decimal(str(question.points))

    if submitted_answer is None:
        return False, Decimal("0")

    if question.type == "mcq":
        # Reject booleans because in Python isinstance(True, int) is True
        if isinstance(submitted_answer, bool) or not isinstance(submitted_answer, int):
            return False, Decimal("0")
        is_correct = submitted_answer == question.correct_index
        return is_correct, max_points if is_correct else Decimal("0")

    if question.type == "fill_blank":
        if not isinstance(submitted_answer, str):
            return False, Decimal("0")
        normalized_submitted = normalize_text_answer(submitted_answer)
        if not normalized_submitted:
            return False, Decimal("0")
        accepted = question.accepted_answers or []
        normalized_accepted = {
            normalize_text_answer(str(ans)) for ans in accepted if str(ans).strip()
        }
        is_correct = normalized_submitted in normalized_accepted
        return is_correct, max_points if is_correct else Decimal("0")

    return False, Decimal("0")
