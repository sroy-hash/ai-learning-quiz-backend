import unittest
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.attempt import Attempt, AttemptAnswer
from app.models.job import AIJob
from app.models.quiz import Question, Quiz
from app.services import attempt_service, quiz_service
from app.services.marking_service import grade_question_answer


class _QuizMemDB:
    def __init__(self, quizzes, questions, attempts, answers):
        self.quizzes = quizzes
        self.questions = questions
        self.attempts = attempts
        self.answers = answers

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, Quiz):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.quizzes.append(obj)
        elif isinstance(obj, Question):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.questions.append(obj)
        elif isinstance(obj, Attempt):
            obj.created_at = getattr(obj, "created_at", None) or now
            self.attempts.append(obj)
        elif isinstance(obj, AttemptAnswer):
            self.answers.append(obj)

    async def delete(self, obj):
        for lst in (self.quizzes, self.questions, self.attempts, self.answers):
            if obj in lst:
                lst.remove(obj)

    async def flush(self): pass
    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, _obj): pass


class TestMarkingServiceUnit(unittest.TestCase):
    def test_mcq_and_fill_blank_marking(self):
        mcq = Question(id=uuid.uuid4(), quiz_id=uuid.uuid4(), position=1, type="mcq", text="2+2?",
                       options=["1", "2", "3", "4"], correct_index=3, points=Decimal("2.0"))
        self.assertEqual(grade_question_answer(mcq, 3), (True, Decimal("2.0")))
        self.assertEqual(grade_question_answer(mcq, 1), (False, Decimal("0")))
        self.assertEqual(grade_question_answer(mcq, True), (False, Decimal("0")))  # bool rejected!
        self.assertEqual(grade_question_answer(mcq, None), (False, Decimal("0")))

        fb = Question(id=uuid.uuid4(), quiz_id=uuid.uuid4(), position=2, type="fill_blank", text="Capital of India?",
                      accepted_answers=["New Delhi"], points=Decimal("3.0"))
        self.assertEqual(grade_question_answer(fb, "  new   delhi "), (True, Decimal("3.0")))
        self.assertEqual(grade_question_answer(fb, "Mumbai"), (False, Decimal("0")))
        self.assertEqual(grade_question_answer(fb, "   "), (False, Decimal("0")))
        self.assertEqual(grade_question_answer(fb, 123), (False, Decimal("0")))


class TestQuizzesAttemptsWorkflow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_id = uuid.uuid4()
        self.course_id = uuid.uuid4()
        self.trainer = CurrentUser(id=uuid.uuid4(), email="tr@t.io", full_name="Trainer", role="trainer", organisation=self.org_id)
        self.learner = CurrentUser(id=uuid.uuid4(), email="lr@t.io", full_name="Learner", role="learner", organisation=self.org_id)
        self.other_learner = CurrentUser(id=uuid.uuid4(), email="lr2@t.io", full_name="Other", role="learner", organisation=self.org_id)

        self.quizzes: list[Quiz] = []
        self.questions: list[Question] = []
        self.attempts: list[Attempt] = []
        self.answers: list[AttemptAnswer] = []
        self.jobs: list[AIJob] = []
        self.db = _QuizMemDB(self.quizzes, self.questions, self.attempts, self.answers)

        async def ensure_access(_db, cid, _u, message="Course not found."):
            if cid != self.course_id:
                from app.core.errors import not_found
                raise not_found(message)

        async def get_quiz(db, qid):
            return next((q for q in self.quizzes if q.id == qid), None)

        async def list_q(db, qid):
            return sorted([q for q in self.questions if q.quiz_id == qid], key=lambda x: x.position)

        async def get_q(db, quiz_id, qid):
            return next((q for q in self.questions if q.id == qid and q.quiz_id == quiz_id), None)

        async def next_qpos(db, qid):
            ps = [q.position for q in self.questions if q.quiz_id == qid]
            return (max(ps) + 1) if ps else 1

        async def list_qz(db, course_id, status_filter, page, page_size):
            rows = [q for q in self.quizzes if q.course_id == course_id and (not status_filter or q.status == status_filter)]
            return [(q, sum(1 for x in self.questions if x.quiz_id == q.id)) for q in rows], len(rows)

        async def fake_enqueue(db, job_type, payload, course_id=None, created_by=None, max_attempts=3, commit=True):
            now = datetime.now(timezone.utc)
            job = AIJob(id=uuid.uuid4(), type=job_type, status="queued", payload=payload, course_id=course_id,
                        created_by=created_by, attempts=0, max_attempts=max_attempts, run_after=now,
                        created_at=now, updated_at=now)
            self.jobs.append(job)
            return job

        async def enrolled(db, cid, uid):
            return cid == self.course_id and uid == self.learner.id

        async def get_att(db, aid):
            return next((a for a in self.attempts if a.id == aid), None)

        async def get_existing(db, qid, uid):
            return next((a for a in self.attempts if a.quiz_id == qid and a.user_id == uid), None)

        async def get_att_ans(db, aid):
            return [a for a in self.answers if a.attempt_id == aid]

        async def list_quiz_att(db, qid, page, page_size):
            rows = [a for a in self.attempts if a.quiz_id == qid]
            return [(a, "Learner", "Quiz") for a in rows], len(rows)

        async def list_user_att(db, uid, page, page_size):
            rows = [a for a in self.attempts if a.user_id == uid]
            return [(a, "Learner", "Quiz") for a in rows], len(rows)

        self._patches = [
            patch.object(quiz_service, "ensure_course_access", ensure_access),
            patch.object(quiz_service, "get_quiz_by_id", get_quiz),
            patch.object(quiz_service, "list_questions_for_quiz", list_q),
            patch.object(quiz_service, "get_question_by_id", get_q),
            patch.object(quiz_service, "get_next_question_position", next_qpos),
            patch.object(quiz_service, "list_quizzes", list_qz),
            patch.object(quiz_service, "enqueue_job", fake_enqueue),
            patch.object(attempt_service, "ensure_course_access", ensure_access),
            patch.object(attempt_service, "get_quiz_by_id", get_quiz),
            patch.object(attempt_service, "list_questions_for_quiz", list_q),
            patch.object(attempt_service, "is_user_enrolled", enrolled),
            patch.object(attempt_service, "get_attempt_by_id", get_att),
            patch.object(attempt_service, "get_existing_attempt", get_existing),
            patch.object(attempt_service, "get_attempt_answers", get_att_ans),
            patch.object(attempt_service, "list_quiz_attempts", list_quiz_att),
            patch.object(attempt_service, "list_user_attempts", list_user_att),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)

        async def fake_db():
            yield self.db

        app.dependency_overrides[get_db] = fake_db
        self._set_user(self.trainer)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._patches:
            p.stop()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_ov)

    def _set_user(self, u: CurrentUser):
        async def _cu():
            return u
        app.dependency_overrides[get_current_user] = _cu

    async def test_quiz_question_publish_export_and_attempt_lifecycle(self):
        # 1. Generate quiz job returns 202
        gen = await self.client.post(f"/api/v1/courses/{self.course_id}/quizzes/generate",
                                     json={"topic_ids": [], "mcq_count": 2, "fill_blank_count": 1, "difficulty": "easy"})
        self.assertEqual(gen.status_code, 202)
        self.assertEqual(gen.json()["type"], "quiz_generation")

        # 2. Create draft quiz
        qz = await self.client.post(f"/api/v1/courses/{self.course_id}/quizzes",
                                    json={"title": "Quiz 1", "difficulty": "medium", "time_limit_minutes": 15})
        self.assertEqual(qz.status_code, 201)
        quiz_id = qz.json()["id"]

        # Publishing empty quiz fails (422)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{quiz_id}/publish")).status_code, 422)

        # 3. Add MCQ + Fill-blank questions
        q1 = await self.client.post(f"/api/v1/quizzes/{quiz_id}/questions", json={
            "type": "mcq", "text": "Which is immutable?", "options": ["list", "tuple", "dict", "set"],
            "correct_index": 1, "points": 2,
        })
        q2 = await self.client.post(f"/api/v1/quizzes/{quiz_id}/questions", json={
            "type": "fill_blank", "text": "Keyword to define a function?", "accepted_answers": ["def"], "points": 3,
        })
        self.assertEqual(q1.status_code, 201)
        self.assertEqual(q2.status_code, 201)

        # Update question & regenerate job
        uq = await self.client.put(f"/api/v1/quizzes/{quiz_id}/questions/{q1.json()['id']}",
                                   json={"text": "Which Python type is immutable?"})
        self.assertEqual(uq.status_code, 200)
        regen = await self.client.post(f"/api/v1/quizzes/{quiz_id}/questions/{q1.json()['id']}/regenerate",
                                       json={"hint": "Make clearer"})
        self.assertEqual(regen.status_code, 202)

        # 4. Learner cannot see draft quiz
        self._set_user(self.learner)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course_id}/quizzes")).json()["total"], 0)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{quiz_id}/attempts")).status_code, 404)

        # 5. Publish & export CSV/JSON
        self._set_user(self.trainer)
        pub = await self.client.post(f"/api/v1/quizzes/{quiz_id}/publish")
        self.assertEqual(pub.status_code, 200)
        self.assertEqual(pub.json()["status"], "published")
        csv_exp = await self.client.get(f"/api/v1/quizzes/{quiz_id}/export?format=csv")
        self.assertEqual(csv_exp.status_code, 200)
        self.assertIn("text/csv", csv_exp.headers.get("content-type", ""))
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{quiz_id}/export?format=xml")).status_code, 400)

        # 6. Learner starts attempt (answers hidden!)
        self._set_user(self.learner)
        start = await self.client.post(f"/api/v1/quizzes/{quiz_id}/attempts")
        self.assertEqual(start.status_code, 201)
        attempt_id = start.json()["id"]
        for sq in start.json()["questions"]:
            self.assertNotIn("correct_index", sq)
            self.assertNotIn("accepted_answers", sq)

        # Duplicate attempt -> 409
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{quiz_id}/attempts")).status_code, 409)

        # Save answers & submit -> auto-marked 5/5 = 100%
        save = await self.client.put(f"/api/v1/attempts/{attempt_id}/answers", json={
            "answers": [
                {"question_id": q1.json()["id"], "answer": 1},
                {"question_id": q2.json()["id"], "answer": "DEF"},
            ]
        })
        self.assertEqual(save.status_code, 204)
        sub = await self.client.post(f"/api/v1/attempts/{attempt_id}/submit")
        self.assertEqual(sub.status_code, 200)
        self.assertEqual(Decimal(str(sub.json()["score"])), Decimal("5"))
        self.assertEqual(Decimal(str(sub.json()["max_score"])), Decimal("5"))

        # Double submit -> 409
        self.assertEqual((await self.client.post(f"/api/v1/attempts/{attempt_id}/submit")).status_code, 409)

        # Other learner cannot view attempt (404)
        self._set_user(self.other_learner)
        self.assertEqual((await self.client.get(f"/api/v1/attempts/{attempt_id}")).status_code, 404)

        # Unenroll/history: learner sees own attempt, trainer sees quiz attempts
        self._set_user(self.learner)
        self.assertEqual((await self.client.get("/api/v1/me/attempts")).json()["total"], 1)
        self._set_user(self.trainer)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{quiz_id}/attempts")).json()["total"], 1)

        # Unpublish & delete question & quiz
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{quiz_id}/unpublish")).status_code, 200)
        self.assertEqual((await self.client.delete(f"/api/v1/quizzes/{quiz_id}/questions/{q2.json()['id']}")).status_code, 204)
        self.assertEqual((await self.client.delete(f"/api/v1/quizzes/{quiz_id}")).status_code, 204)


if __name__ == "__main__":
    unittest.main()
