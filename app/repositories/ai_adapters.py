"""Real SQLAlchemy repository adapters connecting ``app.ai`` pipelines to ``01_schema.sql`` v2.

Each adapter acquires a short-lived ``AsyncSession`` per database operation so
long-running LLM calls never hold open database transactions.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.assignments.schemas import AssignmentEvaluation, GeneratedAssignment
from app.ai.ingestion.repository import DocumentForIngestion
from app.ai.ingestion.types import DocumentStatus, EmbeddedChunk
from app.ai.quiz.schemas import FillBlankQuestion, GeneratedQuiz, MCQQuestion
from app.models.assignments import Assignment, AssignmentCriterion, Submission, SubmissionScore
from app.models.content import EMBEDDING_DIM, Document, DocumentChunk
from app.models.quizzes import Question, QuestionSource, Quiz

SessionMaker = async_sessionmaker[AsyncSession]


class SQLIngestionDocumentRepository:
    """Implements ``app.ai.ingestion.repository.DocumentRepository`` against ``documents``."""

    def __init__(self, session_factory: SessionMaker) -> None:
        self._session_factory = session_factory

    async def get_document_for_ingestion(self, document_id: str) -> DocumentForIngestion:
        doc_uuid = UUID(document_id)
        async with self._session_factory() as session:
            doc = await session.get(Document, doc_uuid)
            if doc is None:
                raise ValueError(f"Document {document_id} not found.")
            return DocumentForIngestion(
                document_id=str(doc.id),
                course_id=str(doc.course_id),
                file_path=doc.storage_path,
            )

    async def set_document_status(
        self,
        document_id: str,
        status: DocumentStatus,
        *,
        error_message: str | None = None,
    ) -> None:
        doc_uuid = UUID(document_id)
        status_val = status.value if isinstance(status, DocumentStatus) else str(status)
        if status_val == "failed" and not error_message:
            error_message = "Document ingestion failed."
        async with self._session_factory() as session:
            doc = await session.get(Document, doc_uuid)
            if doc is None:
                raise ValueError(f"Document {document_id} not found.")
            doc.status = status_val
            doc.error_message = error_message  # on a ready document: a warning for the trainer
            await session.commit()


class SQLIngestionChunkRepository:
    """Implements ``app.ai.ingestion.repository.ChunkRepository`` against ``document_chunks``."""

    def __init__(self, session_factory: SessionMaker) -> None:
        self._session_factory = session_factory

    async def delete_chunks_for_document(self, document_id: str) -> None:
        doc_uuid = UUID(document_id)
        async with self._session_factory() as session:
            await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc_uuid))
            doc = await session.get(Document, doc_uuid)
            if doc is not None:
                doc.chunk_count = 0
            await session.commit()

    async def insert_chunks(self, chunks: list[EmbeddedChunk]) -> None:
        if not chunks:
            return
        doc_uuid = UUID(chunks[0].document_id)
        async with self._session_factory() as session:
            doc = await session.get(Document, doc_uuid)
            if doc is None:
                raise ValueError(f"Document {chunks[0].document_id} not found.")
            rows: list[DocumentChunk] = []
            max_page = 0
            for chunk in chunks:
                if "prompt_injection_detected" in chunk.guardrail_flags:
                    continue  # nothing downstream (quiz, assignment, tutor) may ever read it
                if len(chunk.embedding) != EMBEDDING_DIM:
                    raise ValueError(
                        f"Embedding dimension mismatch: database requires {EMBEDDING_DIM}, "
                        f"got {len(chunk.embedding)}."
                    )
                page_num = chunk.page_number if chunk.page_number and chunk.page_number >= 1 else None
                if page_num and page_num > max_page:
                    max_page = page_num
                rows.append(
                    DocumentChunk(
                        document_id=doc.id,
                        course_id=doc.course_id,
                        chunk_index=chunk.chunk_index,
                        page_number=page_num,
                        content=chunk.text,
                        token_count=max(1, int(chunk.token_count)),
                        embedding=chunk.embedding,
                    )
                )
            session.add_all(rows)
            doc.chunk_count = len(rows)
            if max_page > 0:
                doc.page_count = max_page
            await session.commit()


class SQLQuizRepository:
    """Implements ``app.ai.quiz.dependencies.QuizRepository`` against ``quizzes``, ``questions``, ``question_sources``."""

    def __init__(self, session_factory: SessionMaker, title: str | None = None) -> None:
        self._session_factory = session_factory
        self._title = title

    async def get_existing_question_embeddings(self, course_id: UUID) -> list[list[float]]:
        async with self._session_factory() as session:
            stmt = select(Question.embedding).where(
                Question.course_id == course_id,
                Question.embedding.is_not(None),
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [list(vec) for vec in rows if vec is not None]

    async def get_existing_question_facts(self, course_id: UUID) -> list[str]:
        """Question and answer of every question in the course, so a new quiz can ask about other facts."""
        columns = (Question.text, Question.options, Question.correct_index, Question.accepted_answers)
        async with self._session_factory() as session:
            rows = (await session.execute(select(*columns).where(Question.course_id == course_id))).all()
        return [
            f"{text} [answer: {options[index] if options else answers[0]}]" for text, options, index, answers in rows
        ]

    async def save_quiz(
        self,
        course_id: UUID,
        created_by: UUID,
        difficulty: str,
        quiz: GeneratedQuiz,
        embeddings: list[list[float]],
    ) -> UUID:
        async with self._session_factory() as session:
            quiz_row = Quiz(
                course_id=course_id,
                title=self._title or f"Generated {difficulty.title()} Quiz",
                difficulty=difficulty,
                status="draft",
                created_by=created_by,
            )
            session.add(quiz_row)
            await session.flush()

            for position, (q, emb) in enumerate(zip(quiz.questions, embeddings, strict=True), start=1):
                if emb is not None and len(emb) != EMBEDDING_DIM:
                    raise ValueError(
                        f"Question embedding dimension mismatch: database requires {EMBEDDING_DIM}, "
                        f"got {len(emb)}."
                    )
                q_row = Question(
                    quiz_id=quiz_row.id,
                    course_id=course_id,
                    topic_id=q.topic_id if q.topic_id != course_id else None,  # material without a topic
                    position=position,
                    type=q.type,
                    text=q.text,
                    options=list(q.options) if isinstance(q, MCQQuestion) else None,
                    correct_index=q.correct_index if isinstance(q, MCQQuestion) else None,
                    accepted_answers=list(q.accepted_answers) if isinstance(q, FillBlankQuestion) else None,
                    explanation=q.explanation,
                    difficulty=difficulty,
                    points=Decimal("1"),
                    embedding=emb,
                )
                session.add(q_row)
                await session.flush()
                for chunk_id in dict.fromkeys(q.source_chunk_ids):
                    session.add(QuestionSource(question_id=q_row.id, chunk_id=chunk_id))

            await session.commit()
            return quiz_row.id


class SQLAssignmentRepository:
    """Implements ``app.ai.assignments.schemas.AssignmentRepository`` against v2 assignment tables."""

    def __init__(self, session_factory: SessionMaker, graded_text: str | None = None) -> None:
        self._session_factory = session_factory
        self._graded_text = graded_text  # what the AI read; marks for work replaced meanwhile are dropped

    async def save_assignment(
        self,
        *,
        course_id: UUID,
        created_by: UUID,
        assignment: GeneratedAssignment,
        status: Literal["draft"] = "draft",
    ) -> UUID:
        async with self._session_factory() as session:
            outline_lines = []
            for idx, task in enumerate(assignment.tasks, start=1):
                pts = "; ".join(task.expected_solution_points)
                outline_lines.append(f"Task {idx} ({task.title}): {pts}")

            row = Assignment(
                course_id=course_id,
                title=assignment.title,
                instructions=assignment.instructions,
                tasks=[t.model_dump(mode="json") for t in assignment.tasks],
                model_answer="\n".join(outline_lines) if outline_lines else None,
                status=status,
                created_by=created_by,
            )
            session.add(row)
            await session.flush()

            for pos, crit in enumerate(assignment.rubric, start=1):
                session.add(
                    AssignmentCriterion(
                        assignment_id=row.id,
                        position=pos,
                        name=crit.name,
                        description=crit.description,
                        max_marks=Decimal(str(crit.max_points)),
                    )
                )

            await session.commit()
            return row.id

    async def save_evaluation_feedback(
        self,
        *,
        course_id: UUID,
        assignment_id: UUID,
        submission_id: UUID,
        evaluation: AssignmentEvaluation,
    ) -> UUID:
        async with self._session_factory() as session:
            sub = await session.get(Submission, submission_id, with_for_update=True)
            if sub is None or sub.assignment_id != assignment_id:
                raise ValueError(f"Submission {submission_id} not found for assignment {assignment_id}.")
            if self._graded_text is not None and self._graded_text != sub.text_answer:
                return submission_id

            crit_stmt = select(AssignmentCriterion).where(AssignmentCriterion.assignment_id == assignment_id)
            criteria_by_name = {
                c.name.casefold(): c for c in (await session.execute(crit_stmt)).scalars().all()
            }
            existing_stmt = select(SubmissionScore).where(SubmissionScore.submission_id == submission_id)
            existing_scores = {
                sc.criterion_id: sc for sc in (await session.execute(existing_stmt)).scalars().all()
            }

            for item in evaluation.criterion_scores:
                crit = criteria_by_name.get(item.criterion_name.casefold())
                if crit is None:
                    raise ValueError(
                        f"Criterion {item.criterion_name!r} does not belong to assignment {assignment_id}."
                    )
                ai_val = Decimal(str(item.awarded_points))
                if ai_val > crit.max_marks:
                    raise ValueError(
                        f"AI score {ai_val} exceeds max_marks {crit.max_marks} for {crit.name}."
                    )
                existing = existing_scores.get(crit.id)
                if existing is None:
                    session.add(
                        SubmissionScore(
                            submission_id=submission_id,
                            assignment_id=assignment_id,
                            criterion_id=crit.id,
                            ai_score=ai_val,
                            ai_justification=item.rationale,
                        )
                    )
                else:
                    existing.ai_score = ai_val
                    existing.ai_justification = item.rationale

            sub.ai_grade = evaluation.model_dump(mode="json")
            if sub.status == "submitted":
                sub.status = "ai_graded"
            await session.commit()
            return submission_id
