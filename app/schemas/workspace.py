"""The website's start-up data: one read of every list the signed-in user may see."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class WorkspaceCourse(BaseModel):
    id: UUID
    title: str
    description: str | None
    creator_name: str | None
    created_at: datetime
    ready_document_count: int
    enrollment_count: int
    enrolled_user_ids: list[UUID] = []


class WorkspaceTopic(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    position: int
    question_count: int
    document_count: int


class WorkspaceDocument(BaseModel):
    id: UUID
    course_id: UUID
    filename: str
    size_bytes: int
    status: str
    error_message: str | None
    page_count: int | None
    chunk_count: int
    created_at: datetime
    uploaded_by_name: str | None


class WorkspaceQuiz(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    description: str | None
    difficulty: str
    status: str
    time_limit_minutes: int | None
    due_at: datetime | None
    question_count: int


class WorkspaceAttempt(BaseModel):
    id: UUID
    quiz_id: UUID
    quiz_title: str
    course_id: UUID
    user_id: UUID
    user_name: str
    status: str
    started_at: datetime
    submitted_at: datetime | None
    score: float | None
    max_score: float | None
    question_count: int
    answered_count: int
    correct_count: int


class WorkspaceAssignment(BaseModel):
    id: UUID
    course_id: UUID
    title: str
    instructions: str
    status: str
    due_at: datetime | None
    created_at: datetime
    total_marks: float


class WorkspaceSubmission(BaseModel):
    id: UUID
    assignment_id: UUID
    user_id: UUID
    user_name: str
    status: str
    is_late: bool
    submitted_at: datetime
    final_marks: float | None
    ai_marks: float | None


class WorkspaceTopicAccuracy(BaseModel):
    topic_id: UUID
    course_id: UUID
    title: str
    answered: int
    correct: int


class WorkspaceOut(BaseModel):
    courses: list[WorkspaceCourse]
    topics: list[WorkspaceTopic]
    documents: list[WorkspaceDocument]
    quizzes: list[WorkspaceQuiz]
    attempts: list[WorkspaceAttempt]
    assignments: list[WorkspaceAssignment]
    submissions: list[WorkspaceSubmission]
    topic_accuracy: list[WorkspaceTopicAccuracy]
