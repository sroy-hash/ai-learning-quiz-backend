"""End-to-end runtime tests executing the REAL API, ``ai_jobs`` queue, unified worker,
and SQLAlchemy repository adapters against PostgreSQL 16 + pgvector.

Controlled LLM doubles are injected at the model boundary only; all persistence,
claiming, transactions, constraints, vector storage (1536d), and authorization run
against the real database.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.tutor.schemas import GroundingVerdict
from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.models.assignments import Assignment, AssignmentCriterion, Submission, SubmissionScore
from app.models.content import Document, DocumentChunk
from app.models.platform import AiJob, EvaluationResult, EvaluationRun
from app.models.quizzes import Question, QuestionSource, Quiz
from app.models.tutor import TutorMessage, TutorMessageCitation
from app.repositories import jobs as job_repo
from app.services.job_handlers import build_default_handlers
from app.worker import process_job


def _vec1536(seed: float = 0.0) -> list[float]:
    """Deterministic unit-ish 1536-dimensional embedding vector (never padded 768d)."""
    v = [0.0] * 1536
    idx = int(abs(seed)) % 1536
    v[idx] = 1.0
    if idx + 1 < 1536:
        v[idx + 1] = 0.1
    return v


def _db_available() -> bool:
    async def _ping() -> None:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            async with engine.connect() as conn:
                await conn.execute(select(1))
        finally:
            await engine.dispose()

    try:
        asyncio.run(_ping())
        return True
    except Exception:
        return False


def test_full_runtime_worker_and_api_flows_on_postgres(tmp_path, monkeypatch) -> None:
    if not _db_available():
        pytest.skip("PostgreSQL with pgvector not reachable at DATABASE_URL")

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))

    async def _run_all() -> None:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        sf = async_sessionmaker(engine, expire_on_commit=False)

        admin_id, trainer_id, learner_id, learner2_id = uuid4(), uuid4(), uuid4(), uuid4()
        admin_hdr = {"Authorization": f"Bearer {create_access_token(admin_id, 'admin')}"}
        trainer_hdr = {"Authorization": f"Bearer {create_access_token(trainer_id, 'trainer')}"}
        learner_hdr = {"Authorization": f"Bearer {create_access_token(learner_id, 'learner')}"}
        learner2_hdr = {"Authorization": f"Bearer {create_access_token(learner2_id, 'learner')}"}

        course_id: UUID | None = None
        try:
            # Seed users in real PostgreSQL
            async with sf() as session:
                from app.models.accounts import User

                for uid, role in (
                    (admin_id, "admin"),
                    (trainer_id, "trainer"),
                    (learner_id, "learner"),
                    (learner2_id, "learner"),
                ):
                    session.add(
                        User(
                            id=uid,
                            email=f"{uid.hex}@example.com",
                            password_hash="x",
                            full_name=f"User {role}",
                            role=role,
                        )
                    )
                await session.commit()

            # Shared deterministic 1536d embedding fake
            async def fake_embed(texts, **kwargs):
                return SimpleNamespace(vectors=[_vec1536(i) for i in range(len(texts))])

            monkeypatch.setattr("app.ai.ingestion.pipeline.embed", fake_embed)
            monkeypatch.setattr("app.ai.llm.embed", fake_embed)

            with TestClient(app) as client:
                # Create course + topic + enroll learner (NOT learner2)
                r = client.post(
                    "/api/v1/courses",
                    json={"title": f"Runtime E2E {uuid4().hex[:8]}"},
                    headers=trainer_hdr,
                )
                assert r.status_code == 201, r.text
                course_id = UUID(r.json()["id"])

                t_resp = client.post(
                    f"/api/v1/courses/{course_id}/topics",
                    json={"title": "Python Basics"},
                    headers=trainer_hdr,
                )
                assert t_resp.status_code == 201, t_resp.text
                topic_id = UUID(t_resp.json()["id"])

                enr = client.post(
                    f"/api/v1/courses/{course_id}/enrollments",
                    json={"user_ids": [str(learner_id)]},
                    headers=trainer_hdr,
                )
                assert enr.status_code == 201, enr.text

                # ── FLOW A: Document Upload -> Worker Ingestion -> Ready ──
                up = client.post(
                    f"/api/v1/courses/{course_id}/documents",
                    files={
                        "file": (
                            "python.md",
                            b"# Python\nThe def keyword defines functions. Tuples are immutable.",
                        )
                    },
                    data={"topic_id": str(topic_id)},
                    headers=trainer_hdr,
                )
                assert up.status_code == 202, up.text
                doc_id = UUID(up.json()["document"]["id"])

                async with sf() as session:
                    job = await job_repo.claim_next_job(session, worker_id="test-w1")
                    assert job is not None and job.type == "ingest"
                    assert not any(k.startswith("_") for k in job.payload)
                    await session.commit()

                handlers = build_default_handlers(session_factory=sf)
                await process_job(
                    job.id,
                    job.type,
                    dict(job.payload),
                    job.created_by,
                    session_factory=sf,
                    handlers=handlers,
                )

                async with sf() as session:
                    doc = await session.get(Document, doc_id)
                    assert doc is not None and doc.status == "ready"
                    assert doc.chunk_count >= 1
                    chunks = list(
                        (
                            await session.execute(
                                select(DocumentChunk).where(DocumentChunk.document_id == doc_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(chunks) == doc.chunk_count
                    assert len(chunks[0].embedding) == 1536
                    chunk_id = chunks[0].id

                # ── FLOW B: Quiz Generation -> Worker -> Questions + QuestionSource ──
                class _QuizLLM:
                    def __init__(self, _cid: UUID) -> None:
                        self._calls = 0

                    async def generate_structured(self, prompt, schema):
                        self._calls += 1
                        if "Focus on tuple immutability" in prompt:
                            return schema.model_validate(
                                {
                                    "questions": [
                                        {
                                            "type": "mcq",
                                            "text": "Which sequence type is immutable in Python?",
                                            "options": ["tuple", "list", "dict", "set"],
                                            "correct_index": 0,
                                            "explanation": "Tuples are immutable.",
                                            "topic_id": str(topic_id),
                                            "source_chunk_ids": [str(chunk_id)],
                                        }
                                    ]
                                }
                            )
                        return schema.model_validate(
                            {
                                "questions": [
                                    {
                                        "type": "mcq",
                                        "text": "Which keyword defines a function in Python?",
                                        "options": ["def", "for", "if", "try"],
                                        "correct_index": 0,
                                        "explanation": "The def keyword defines functions.",
                                        "topic_id": str(topic_id),
                                        "source_chunk_ids": [str(chunk_id)],
                                    },
                                    {
                                        "type": "fill_blank",
                                        "text": "In Python, tuples are _____ sequences.",
                                        "accepted_answers": ["immutable"],
                                        "explanation": "Tuples are immutable.",
                                        "topic_id": str(topic_id),
                                        "source_chunk_ids": [str(chunk_id)],
                                    },
                                ]
                            }
                        )

                    async def embed(self, texts):
                        return [_vec1536(100 + len(t)) for t in texts]

                q_gen = client.post(
                    f"/api/v1/courses/{course_id}/quizzes/generate",
                    json={"topic_ids": [str(topic_id)], "question_counts": {"mcq": 1, "fill_blank": 1}},
                    headers=trainer_hdr,
                )
                assert q_gen.status_code == 202, q_gen.text

                async with sf() as session:
                    q_job = await job_repo.claim_next_job(session, worker_id="test-w1")
                    assert q_job is not None and q_job.type == "quiz_generation"
                    assert not any(k.startswith("_") for k in q_job.payload)
                    await session.commit()

                handlers_quiz = build_default_handlers(
                    session_factory=sf,
                    quiz_llm_factory=_QuizLLM,
                )
                await process_job(
                    q_job.id,
                    q_job.type,
                    dict(q_job.payload),
                    q_job.created_by,
                    session_factory=sf,
                    handlers=handlers_quiz,
                )

                async with sf() as session:
                    q_job_done = await session.get(AiJob, q_job.id)
                    assert q_job_done is not None and q_job_done.status == "succeeded", q_job_done.error
                    quiz_id = UUID(q_job_done.result["quiz_id"])
                    quiz_row = await session.get(Quiz, quiz_id)
                    assert quiz_row is not None and quiz_row.status == "draft"
                    qs = list(
                        (
                            await session.execute(
                                select(Question).where(Question.quiz_id == quiz_id).order_by(Question.position.asc())
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(qs) == 2
                    target_q, sibling_q = qs[0], qs[1]
                    src_rows = list(
                        (
                            await session.execute(
                                select(QuestionSource).where(QuestionSource.question_id == target_q.id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert [sr.chunk_id for sr in src_rows] == [chunk_id]

                # ── FLOW C: Regenerate Single Question (preserve sibling) ──
                regen = client.post(
                    f"/api/v1/quizzes/{quiz_id}/questions/{target_q.id}/regenerate",
                    json={"hint": "Focus on tuple immutability"},
                    headers=trainer_hdr,
                )
                assert regen.status_code == 202, regen.text
                # Learner cannot regenerate
                assert (
                    client.post(
                        f"/api/v1/quizzes/{quiz_id}/questions/{target_q.id}/regenerate",
                        headers=learner_hdr,
                    ).status_code
                    == 403
                )

                async with sf() as session:
                    rg_job = await job_repo.claim_next_job(session, worker_id="test-w1")
                    assert rg_job is not None and rg_job.type == "quiz_generation"
                    await session.commit()

                await process_job(
                    rg_job.id,
                    rg_job.type,
                    dict(rg_job.payload),
                    rg_job.created_by,
                    session_factory=sf,
                    handlers=handlers_quiz,
                )

                async with sf() as session:
                    rg_done = await session.get(AiJob, rg_job.id)
                    assert rg_done is not None and rg_done.status == "succeeded", rg_done.error
                    updated_target = await session.get(Question, target_q.id)
                    unchanged_sibling = await session.get(Question, sibling_q.id)
                    assert updated_target is not None and "immutable" in updated_target.text.lower()
                    assert unchanged_sibling is not None and unchanged_sibling.text == sibling_q.text

                # ── FLOW D: Assignment Generation + Criteria + Auth ──
                class _AssignLLM:
                    def __init__(self, _cid: UUID) -> None:
                        pass

                    async def generate_structured(self, prompt, schema, *, caller):
                        name = schema.__name__
                        if name == "RubricDraft":
                            return schema.model_validate(
                                {
                                    "rubric": [
                                        {
                                            "name": "Accuracy",
                                            "description": "Conceptually accurate.",
                                            "max_points": 5,
                                        }
                                    ]
                                }
                            )
                        if name == "AssignmentDraft":
                            return schema.model_validate(
                                {
                                    "title": "Python Functions Task",
                                    "instructions": "Explain def and tuples.",
                                    "tasks": [
                                        {
                                            "title": "Functions",
                                            "prompt": "Explain the def keyword.",
                                            "expected_solution_points": ["def defines functions"],
                                            "topic_id": str(topic_id),
                                            "source_chunk_ids": [str(chunk_id)],
                                        }
                                    ],
                                }
                            )
                        return schema.model_validate(
                            {
                                "criterion_scores": [
                                    {
                                        "criterion_name": "Accuracy",
                                        "awarded_points": 4,
                                        "max_points": 5,
                                        "rationale": "Clear explanation.",
                                    }
                                ],
                                "total_points": 4,
                                "max_points": 5,
                                "overall_feedback": "Good work.",
                            }
                        )

                a_gen = client.post(
                    f"/api/v1/courses/{course_id}/assignments/generate",
                    json={
                        "topic_ids": [str(topic_id)],
                        "task_count": 1,
                        "difficulty": "easy",
                        "learning_objectives": ["Explain Python def."],
                    },
                    headers=trainer_hdr,
                )
                assert a_gen.status_code == 202, a_gen.text

                async with sf() as session:
                    a_job = await job_repo.claim_next_job(session, worker_id="test-w1")
                    assert a_job is not None and a_job.type == "assignment_generation"
                    await session.commit()

                handlers_assign = build_default_handlers(
                    session_factory=sf,
                    assignment_llm_factory=_AssignLLM,
                )
                await process_job(
                    a_job.id,
                    a_job.type,
                    dict(a_job.payload),
                    a_job.created_by,
                    session_factory=sf,
                    handlers=handlers_assign,
                )

                async with sf() as session:
                    a_done = await session.get(AiJob, a_job.id)
                    assert a_done is not None and a_done.status == "succeeded", a_done.error
                    assignment_id = UUID(a_done.result["assignment_id"])
                    a_row = await session.get(Assignment, assignment_id)
                    assert a_row is not None and a_row.status == "draft"
                    crits = list(
                        (
                            await session.execute(
                                select(AssignmentCriterion).where(
                                    AssignmentCriterion.assignment_id == assignment_id
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(crits) == 1 and crits[0].name == "Accuracy"
                    crit_id = crits[0].id

                # Publish assignment; verify learner sees no private criteria & learner2 is blocked
                assert client.post(f"/api/v1/assignments/{assignment_id}/publish", headers=trainer_hdr).status_code == 200
                learner_view = client.get(f"/api/v1/assignments/{assignment_id}", headers=learner_hdr)
                assert learner_view.status_code == 200
                assert "criteria" not in learner_view.json() and "model_answer" not in learner_view.json()
                assert client.get(f"/api/v1/assignments/{assignment_id}", headers=learner2_hdr).status_code == 404
                assert (
                    client.post(
                        f"/api/v1/assignments/{assignment_id}/submissions",
                        json={"text_answer": "Unenrolled attempt."},
                        headers=learner2_hdr,
                    ).status_code
                    == 404
                )

                # ── FLOW E: Submission -> AI Grading Job -> Trainer Final Grade ──
                sub_resp = client.post(
                    f"/api/v1/assignments/{assignment_id}/submissions",
                    json={"text_answer": "The def keyword defines functions in Python."},
                    headers=learner_hdr,
                )
                assert sub_resp.status_code == 202, sub_resp.text
                sub_id = UUID(sub_resp.json()["submission_id"])

                async with sf() as session:
                    g_job = await job_repo.claim_next_job(session, worker_id="test-w1")
                    assert g_job is not None and g_job.type == "grading"
                    assert not any(k.startswith("_") for k in g_job.payload)
                    await session.commit()

                await process_job(
                    g_job.id,
                    g_job.type,
                    dict(g_job.payload),
                    g_job.created_by,
                    session_factory=sf,
                    handlers=handlers_assign,
                )

                async with sf() as session:
                    sub_row = await session.get(Submission, sub_id)
                    assert sub_row is not None and sub_row.status == "ai_graded"
                    sc_rows = list(
                        (
                            await session.execute(
                                select(SubmissionScore).where(SubmissionScore.submission_id == sub_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(sc_rows) == 1
                    assert float(sc_rows[0].ai_score) == 4.0
                    assert sc_rows[0].final_score is None

                grade_resp = client.patch(
                    f"/api/v1/submissions/{sub_id}/grade",
                    json={"scores": [{"criterion_id": str(crit_id), "final_score": 5.0}], "feedback": "Well done"},
                    headers=trainer_hdr,
                )
                assert grade_resp.status_code == 200 and grade_resp.json()["final_marks"] == 5.0

                # ── FLOW F: Tutor API -> Real Grounded/Refused Persistence & Ownership ──
                conv_resp = client.post(
                    f"/api/v1/courses/{course_id}/tutor/conversations",
                    json={"title": "Study Chat"},
                    headers=learner_hdr,
                )
                assert conv_resp.status_code == 201, conv_resp.text
                conv_id = UUID(conv_resp.json()["id"])

                # Cross-user access blocked
                assert client.get(f"/api/v1/tutor/conversations/{conv_id}", headers=learner2_hdr).status_code == 403
                # Unenrolled learner cannot create conversation
                assert (
                    client.post(
                        f"/api/v1/courses/{course_id}/tutor/conversations",
                        json={"title": "Intrude"},
                        headers=learner2_hdr,
                    ).status_code
                    == 404
                )

                async def _tutor_llm(messages):
                    return "The def keyword defines functions [1]."

                async def _grounding_ok(q, a, cs):
                    return GroundingVerdict(supported=True, reason="Supported.")

                monkeypatch.setattr("app.api.tutor.make_llm", lambda *_a, **_kw: _tutor_llm)
                monkeypatch.setattr("app.api.tutor.make_grounding_checker", lambda *_a, **_kw: _grounding_ok)

                msg_resp = client.post(
                    f"/api/v1/tutor/conversations/{conv_id}/messages",
                    json={"content": "I am student@example.com, what does def do?"},
                    headers=learner_hdr,
                )
                assert msg_resp.status_code == 200
                body_text = msg_resp.text
                assert "event: token" in body_text
                assert "event: citations" in body_text
                assert "event: done" in body_text

                async with sf() as session:
                    msgs = list(
                        (
                            await session.execute(
                                select(TutorMessage)
                                .where(TutorMessage.conversation_id == conv_id)
                                .order_by(TutorMessage.created_at.asc())
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(msgs) == 2
                    assert "student@example.com" not in msgs[0].content
                    assert msgs[1].grounded is True
                    assert "pii_masked" in (msgs[1].guardrail_flags or [])
                    cits = list(
                        (
                            await session.execute(
                                select(TutorMessageCitation).where(
                                    TutorMessageCitation.message_id == msgs[1].id
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(cits) == 1 and cits[0].chunk_id == chunk_id

                # ── FLOW G: Evaluation Job -> Real EvaluationResult Persistence ──
                ec = client.post(
                    f"/api/v1/courses/{course_id}/eval-cases",
                    json={
                        "question": "What does def do?",
                        "reference_answer": "def defines functions.",
                    },
                    headers=trainer_hdr,
                )
                assert ec.status_code == 201, ec.text
                ev_trig = client.post(
                    f"/api/v1/courses/{course_id}/evaluations",
                    json={"config": {"mode": "test"}},
                    headers=admin_hdr,
                )
                assert ev_trig.status_code == 202, ev_trig.text
                eval_run_id = UUID(ev_trig.json()["evaluation_run_id"])

                async with sf() as session:
                    e_job = await job_repo.claim_next_job(session, worker_id="test-w1")
                    assert e_job is not None and e_job.type == "evaluation"
                    await session.commit()

                handlers_eval = build_default_handlers(
                    session_factory=sf,
                    tutor_llm_factory=lambda _c: _tutor_llm,
                    grounding_checker_factory=lambda _c: _grounding_ok,
                    embedding_fn=fake_embed,
                )
                await process_job(
                    e_job.id,
                    e_job.type,
                    dict(e_job.payload),
                    e_job.created_by,
                    session_factory=sf,
                    handlers=handlers_eval,
                )

                async with sf() as session:
                    run_row = await session.get(EvaluationRun, eval_run_id)
                    assert run_row is not None and run_row.status == "completed"
                    assert run_row.metrics["total_cases"] == 1
                    assert run_row.metrics["grounded_rate"] == 1.0
                    ev_results = list(
                        (
                            await session.execute(
                                select(EvaluationResult).where(EvaluationResult.run_id == eval_run_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(ev_results) == 1

                # ── FLOW H: Worker refuses missing created_by (no course_id fallback) ──
                with pytest.raises(ValueError, match="created_by"):
                    await handlers_quiz["quiz_generation"](
                        {"course_id": str(course_id), "topic_ids": [str(topic_id)], "question_counts": {"mcq": 1}},
                        None,
                        None,
                    )
        finally:
            async with sf() as session:
                if course_id is not None:
                    from sqlalchemy import delete as sa_delete
                    await session.execute(sa_delete(Question).where(Question.course_id == course_id))
                    await session.execute(sa_delete(AiJob).where(AiJob.course_id == course_id))
                    c_row = await session.get(
                        __import__("app.models.content", fromlist=["Course"]).Course, course_id
                    )
                    if c_row is not None:
                        await session.delete(c_row)
                await session.commit()
            from app.models.accounts import User
            async with sf() as session:
                for uid in (admin_id, trainer_id, learner_id, learner2_id):
                    u_row = await session.get(User, uid)
                    if u_row is not None:
                        await session.delete(u_row)
                await session.commit()
            await engine.dispose()

    asyncio.run(_run_all())
