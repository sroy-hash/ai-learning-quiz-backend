"""Canonical SQLAlchemy models matching ``docs/project-reference/01_schema.sql`` (v2)."""

from app.models.accounts import Invitation, RefreshToken, User
from app.models.assignments import (
    Assignment,
    AssignmentCriterion,
    Submission,
    SubmissionScore,
)
from app.models.base import Base
from app.models.content import Course, Document, DocumentChunk, Enrollment, Topic
from app.models.platform import (
    AiJob,
    EvalCase,
    EvaluationResult,
    EvaluationRun,
    UsageEvent,
)
from app.models.quizzes import Attempt, AttemptAnswer, Question, QuestionSource, Quiz
from app.models.tutor import TutorConversation, TutorMessage, TutorMessageCitation

__all__ = [
    "AiJob",
    "Assignment",
    "AssignmentCriterion",
    "Attempt",
    "AttemptAnswer",
    "Base",
    "Course",
    "Document",
    "DocumentChunk",
    "Enrollment",
    "EvalCase",
    "EvaluationResult",
    "EvaluationRun",
    "Invitation",
    "Question",
    "QuestionSource",
    "Quiz",
    "RefreshToken",
    "Submission",
    "SubmissionScore",
    "Topic",
    "TutorConversation",
    "TutorMessage",
    "TutorMessageCitation",
    "UsageEvent",
    "User",
]
