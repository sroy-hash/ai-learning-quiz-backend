"""One example per JSON request body, shown in /docs. tests/test_cors_and_openapi.py checks that each one is valid."""

from typing import Any

from fastapi import FastAPI

_ID = "3f0c6a1e-8a3b-4c57-9f4e-2f5d3a1b7c90"
_OTHER_ID = "b7a1c2d3-1111-4222-8333-444455556666"
_QUESTION = {
    "type": "mcq",
    "text": "What does an embedding represent?",
    "options": ["The length of a text", "The author of a text", "The meaning of a text", "The language of a text"],
    "correct_index": 2,
    "explanation": "An embedding is a list of numbers that represents the meaning of a text.",
    "topic_id": _ID,
    "points": 1,
}
_QUIZ = {
    "title": "RAG fundamentals",
    "difficulty": "medium",
    "time_limit_minutes": 15,
    "due_at": "2030-01-31T17:00:00Z",
}

EXAMPLES: dict[str, dict[str, Any]] = {
    "AcceptInviteRequest": {"token": "token-from-the-link", "name": "Asha Kulkarni", "password": "a-long-password"},
    "AnswerSave": {
        "answers": [{"question_id": _ID, "selected_index": 2}, {"question_id": _OTHER_ID, "text": "cosine"}]
    },
    "AssignmentGenerateRequest": {
        "topic_ids": [_ID],
        "task_count": 1,
        "difficulty": "medium",
        "learning_objectives": ["Explain how hybrid search combines two result lists"],
    },
    "AssignmentUpdate": {
        "title": "Design a search",
        "due_at": "2030-01-31T17:00:00Z",
        "criteria": [{"name": "Reasoning", "description": "Gives a reason for each choice", "max_marks": 10}],
    },
    "ChangePasswordRequest": {"current_password": "the-old-password", "new_password": "a-new-long-password"},
    "ConversationCreate": {"title": "Questions about chunking"},
    "CourseCreate": {"title": "Week 3: Retrieval", "description": "How a tutor finds the right passage"},
    "CourseUpdate": {"title": "Week 3: Retrieval-Augmented Generation"},
    "EnrollRequest": {"user_ids": [_ID]},
    "EvalCaseCreate": {"question": "How large is the overlap?", "reference_answer": "120 tokens."},
    "EvaluationRunRequest": {"config": {"scores": True, "max_cases": 5}},
    "ForgotPasswordRequest": {"email": "learner@example.com"},
    "GradeSubmissionRequest": {
        "scores": [{"criterion_id": _ID, "final_score": 8, "comment": "Clear and correct."}],
        "feedback": "Good work.",
    },
    "InvitationCreate": {"email": "trainer@example.com", "role": "trainer"},
    "LoginRequest": {"email": "trainer@example.com", "password": "a-long-password"},
    "MessageCreate": {"content": "Why do neighbouring chunks overlap?"},
    "ProfileUpdate": {"name": "Asha Kulkarni"},
    "QuestionCreate": _QUESTION,
    "QuestionUpdate": _QUESTION,
    "QuizCreate": _QUIZ,
    "QuizGenerateRequest": {
        "topic_ids": [_ID],
        "question_counts": {"mcq": 8, "fill_blank": 2},
        "difficulty": "medium",
    },
    "QuizUpdate": _QUIZ,
    "RefreshRequest": {"refresh_token": "the-refresh-token-from-login"},
    "TaskRewriteRequest": {"hint": "Let the learner write a small example"},
    "AssignmentCreate": {
        "title": "Lists in practice",
        "instructions": "Answer each task in a few sentences.",
        "tasks": [{"title": "Slicing", "prompt": "Explain what a[1:3] returns and why."}],
        "criteria": [{"name": "Correctness", "description": "The explanation is right", "max_marks": 10}],
    },
    "QuestionOrder": {"question_ids": ["3fa85f64-5717-4562-b3fc-2c963f66afa6"]},
    "RegenerateRequest": {"hint": "Ask about the overlap instead"},
    "ResetPasswordRequest": {"token": "token-from-the-link", "password": "a-new-long-password"},
    "SearchRequest": {"query": "overlap between chunks", "top_k": 5, "mode": "hybrid"},
    "SubmissionCreate": {"text_answer": "Keyword search finds the exact code because ..."},
    "TopicCreate": {"title": "Hybrid search"},
    "TopicUpdate": {"position": 1},
    "UserRoleUpdate": {"role": "trainer"},
}


def add_examples(app: FastAPI) -> None:
    build = app.openapi

    def openapi() -> dict[str, Any]:
        spec = build()  # FastAPI builds it once and then returns the same object
        schemas = spec.get("components", {}).get("schemas", {})
        for name, example in EXAMPLES.items():
            if name in schemas:
                schemas[name]["example"] = example
        return spec

    app.openapi = openapi  # type: ignore[method-assign]
