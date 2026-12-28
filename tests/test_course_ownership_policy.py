import unittest
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.attempt import Attempt, AttemptAnswer
from app.models.job import AIJob
from app.models.quiz import Question, Quiz
from app.models.reference import Course, Enrollment, Topic
from app.services import attempt_service, course_service, quiz_service


class _ScalarResult:
    def __init__(self, rows):
        self._rows = rows

    def one_or_none(self):
        return self._rows[0] if self._rows else None

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None


class _PolicyMemDB:
    """
    Minimal in-memory DB that executes REAL `app/core/rbac.py` `can_access_course`
    queries against Course and Enrollment rows so we observe ACTUAL RBAC behavior.
    """

    def __init__(self, courses, topics, enrollments, quizzes, questions, attempts, answers):
        self.courses = courses
        self.topics = topics
        self.enrollments = enrollments
        self.quizzes = quizzes
        self.questions = questions
        self.attempts = attempts
        self.answers = answers

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, Topic):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.topics.append(obj)
        elif isinstance(obj, Quiz):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.quizzes.append(obj)
        elif isinstance(obj, Question):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.questions.append(obj)
        elif isinstance(obj, Attempt):
            self.attempts.append(obj)
        elif isinstance(obj, AttemptAnswer):
            self.answers.append(obj)

    async def delete(self, obj):
        for lst in (self.topics, self.quizzes, self.questions):
            if obj in lst:
                lst.remove(obj)

    async def execute(self, stmt):
        sql = " ".join(str(stmt).lower().split())
        params = list(stmt.compile().params.values())
        if "from courses" in sql:
            cid = next((v for v in params if isinstance(v, uuid.UUID)), None)
            match = next((c for c in self.courses if c.id == cid), None)
            return _ScalarResult([(match.id, match.created_by)] if match else [])
        if "from enrollments" in sql:
            uuids = [v for v in params if isinstance(v, uuid.UUID)]
            if len(uuids) >= 2:
                cid, uid = uuids[0], uuids[1]
                match = next((e.id for e in self.enrollments if e.course_id == cid and e.user_id == uid), None)
                return _ScalarResult([match] if match else [])
            return _ScalarResult([])
        raise AssertionError(f"Unexpected SQL in _PolicyMemDB: {sql}")

    async def flush(self): pass
    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, obj):
        now = datetime.now(timezone.utc)
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = now


class TestCourseOwnershipPolicy(unittest.IsolatedAsyncioTestCase):
    """
    Documents and verifies the ACTUAL current authorization behavior of
    `can_access_course` / `ensure_course_access` across all 7 actor types:
    owner_trainer, enrolled_trainer, other_trainer, enrolled_learner,
    other_learner, admin, super_admin.
    """

    async def asyncSetUp(self):
        now = datetime.now(timezone.utc)
        self.org_id = uuid.uuid4()
        self.owner_trainer = CurrentUser(id=uuid.uuid4(), email="owner@t.io", full_name="Owner", role="trainer", organisation=self.org_id)
        self.enrolled_trainer = CurrentUser(id=uuid.uuid4(), email="enr_tr@t.io", full_name="EnrTrainer", role="trainer", organisation=self.org_id)
        self.other_trainer = CurrentUser(id=uuid.uuid4(), email="other_tr@t.io", full_name="OtherTrainer", role="trainer", organisation=self.org_id)
        self.enrolled_learner = CurrentUser(id=uuid.uuid4(), email="lr1@t.io", full_name="Learner1", role="learner", organisation=self.org_id)
        self.other_learner = CurrentUser(id=uuid.uuid4(), email="lr2@t.io", full_name="Learner2", role="learner", organisation=self.org_id)
        self.admin = CurrentUser(id=uuid.uuid4(), email="ad@t.io", full_name="Admin", role="admin", organisation=self.org_id)
        self.super_admin = CurrentUser(id=uuid.uuid4(), email="sa@t.io", full_name="SuperAdmin", role="super_admin", organisation=self.org_id)

        self.course = Course(
            id=uuid.uuid4(), title="Owner Course", description="desc",
            status="active", created_by=self.owner_trainer.id, created_at=now, updated_at=now,
        )
        self.topic = Topic(
            id=uuid.uuid4(), course_id=self.course.id, title="Topic 1", position=1,
            created_at=now, updated_at=now,
        )
        self.enrollments = [
            Enrollment(id=uuid.uuid4(), course_id=self.course.id, user_id=self.enrolled_trainer.id, enrolled_by=self.owner_trainer.id, enrolled_at=now),
            Enrollment(id=uuid.uuid4(), course_id=self.course.id, user_id=self.enrolled_learner.id, enrolled_by=self.owner_trainer.id, enrolled_at=now),
        ]
        self.quiz = Quiz(
            id=uuid.uuid4(), course_id=self.course.id, title="Draft Quiz",
            difficulty="easy", status="draft", created_by=self.owner_trainer.id,
            created_at=now, updated_at=now,
        )
        self.question = Question(
            id=uuid.uuid4(), quiz_id=self.quiz.id, course_id=self.course.id, topic_id=self.topic.id,
            position=1, type="mcq", text="2+2?", options=["1", "2", "3", "4"],
            correct_index=3, difficulty="easy", points=Decimal("1"),
            created_at=now, updated_at=now,
        )
        self.attempt = Attempt(
            id=uuid.uuid4(), quiz_id=self.quiz.id, user_id=self.enrolled_learner.id,
            status="submitted", question_order=[str(self.question.id)],
            started_at=now, submitted_at=now, score=Decimal("1"), max_score=Decimal("1"),
        )
        self.courses = [self.course]
        self.topics = [self.topic]
        self.quizzes = [self.quiz]
        self.questions = [self.question]
        self.attempts = [self.attempt]
        self.answers: list[AttemptAnswer] = []
        self.db = _PolicyMemDB(
            self.courses, self.topics, self.enrollments,
            self.quizzes, self.questions, self.attempts, self.answers,
        )

        # Patch only data-lookup repo helpers — DO NOT mock ensure_course_access / can_access_course!
        async def get_topic(_db, tid):
            return next((t for t in self.topics if t.id == tid), None)

        async def list_topics(_db, cid):
            return [t for t in self.topics if t.course_id == cid]

        async def next_tpos(_db, cid):
            return len([t for t in self.topics if t.course_id == cid]) + 1

        async def get_quiz(_db, qid):
            return next((q for q in self.quizzes if q.id == qid), None)

        async def list_qs(_db, qid):
            return [q for q in self.questions if q.quiz_id == qid]

        async def get_q(_db, qid, question_id):
            return next((q for q in self.questions if q.quiz_id == qid and q.id == question_id), None)

        async def next_qpos(_db, qid):
            return len([q for q in self.questions if q.quiz_id == qid]) + 1

        async def list_qz(db, course_id, status_filter, page, page_size):
            rows = [q for q in self.quizzes if q.course_id == course_id and (not status_filter or q.status == status_filter)]
            return [(q, len([x for x in self.questions if x.quiz_id == q.id])) for q in rows], len(rows)

        async def topic_ok(_db, tid, cid):
            return any(t.id == tid and t.course_id == cid for t in self.topics)

        async def fake_enqueue(db, job_type, payload, course_id=None, created_by=None, max_attempts=3, commit=True):
            now_ = datetime.now(timezone.utc)
            return AIJob(id=uuid.uuid4(), type=job_type, status="queued", payload=payload,
                         course_id=course_id, created_by=created_by, attempts=0,
                         max_attempts=max_attempts, run_after=now_, created_at=now_, updated_at=now_)

        async def get_att(_db, aid):
            return next((a for a in self.attempts if a.id == aid), None)

        async def get_att_ans(_db, aid):
            return [a for a in self.answers if a.attempt_id == aid]

        async def list_quiz_att(_db, qid, page, page_size):
            rows = [a for a in self.attempts if a.quiz_id == qid]
            return [(a, "Draft Quiz", "Learner1") for a in rows], len(rows)

        async def list_user_att(_db, uid, page, page_size):
            rows = [a for a in self.attempts if a.user_id == uid]
            return [(a, "Draft Quiz", "Learner1") for a in rows], len(rows)

        self._patches = [
            patch.object(course_service, "get_topic_by_id", get_topic),
            patch.object(course_service, "list_topics_for_course", list_topics),
            patch.object(course_service, "get_next_topic_position", next_tpos),
            patch.object(quiz_service, "get_quiz_by_id", get_quiz),
            patch.object(quiz_service, "list_questions_for_quiz", list_qs),
            patch.object(quiz_service, "get_question_by_id", get_q),
            patch.object(quiz_service, "get_next_question_position", next_qpos),
            patch.object(quiz_service, "list_quizzes", list_qz),
            patch.object(quiz_service, "topic_belongs_to_course", topic_ok),
            patch.object(quiz_service, "enqueue_job", fake_enqueue),
            patch.object(attempt_service, "get_quiz_by_id", get_quiz),
            patch.object(attempt_service, "list_questions_for_quiz", list_qs),
            patch.object(attempt_service, "get_attempt_by_id", get_att),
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
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._patches:
            p.stop()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_ov)

    def _as(self, user: CurrentUser):
        async def _cu():
            return user
        app.dependency_overrides[get_current_user] = _cu

    async def test_topic_authorization_actual_policy(self):
        # Owner trainer: allowed
        self._as(self.owner_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course.id}/topics")).status_code, 200)
        self.assertEqual((await self.client.post(f"/api/v1/courses/{self.course.id}/topics", json={"title": "Owner New"})).status_code, 201)
        self.assertEqual((await self.client.patch(f"/api/v1/topics/{self.topic.id}", json={"title": "Owner Edit"})).status_code, 200)

        # Enrolled NON-OWNER trainer: CURRENT BEHAVIOR allows mutations via can_access_course()!
        self._as(self.enrolled_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course.id}/topics")).status_code, 200)
        self.assertEqual((await self.client.post(f"/api/v1/courses/{self.course.id}/topics", json={"title": "EnrTr New"})).status_code, 201)
        self.assertEqual((await self.client.patch(f"/api/v1/topics/{self.topic.id}", json={"title": "EnrTr Edit"})).status_code, 200)
        self.assertEqual((await self.client.delete(f"/api/v1/topics/{self.topic.id}")).status_code, 204)

        # Non-enrolled trainer: blocked (404)
        extra_topic = Topic(id=uuid.uuid4(), course_id=self.course.id, title="T2", position=2, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
        self.topics.append(extra_topic)
        self._as(self.other_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course.id}/topics")).status_code, 404)
        self.assertEqual((await self.client.post(f"/api/v1/courses/{self.course.id}/topics", json={"title": "No"})).status_code, 404)
        self.assertEqual((await self.client.patch(f"/api/v1/topics/{extra_topic.id}", json={"title": "No"})).status_code, 404)
        self.assertEqual((await self.client.delete(f"/api/v1/topics/{extra_topic.id}")).status_code, 404)

        # Learner: can list enrolled topics, blocked (403) on mutations
        self._as(self.enrolled_learner)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course.id}/topics")).status_code, 200)
        self.assertEqual((await self.client.post(f"/api/v1/courses/{self.course.id}/topics", json={"title": "No"})).status_code, 403)
        self.assertEqual((await self.client.patch(f"/api/v1/topics/{extra_topic.id}", json={"title": "No"})).status_code, 403)
        self.assertEqual((await self.client.delete(f"/api/v1/topics/{extra_topic.id}")).status_code, 403)

        # Admin & Super Admin: allowed
        for privileged in (self.admin, self.super_admin):
            self._as(privileged)
            self.assertEqual((await self.client.patch(f"/api/v1/topics/{extra_topic.id}", json={"title": "Admin Edit"})).status_code, 200)

    async def test_quiz_and_question_authorization_actual_policy(self):
        # Enrolled NON-OWNER trainer: CURRENT BEHAVIOR allows read, update, question mgmt, publish, unpublish, export, regen!
        self._as(self.enrolled_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}")).status_code, 200)
        self.assertEqual((await self.client.put(f"/api/v1/quizzes/{self.quiz.id}", json={"title": "EnrTr Rename"})).status_code, 200)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{self.quiz.id}/publish")).status_code, 200)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{self.quiz.id}/unpublish")).status_code, 200)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}/export?format=csv")).status_code, 200)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{self.quiz.id}/questions/{self.question.id}/regenerate", json={})).status_code, 202)
        self.assertEqual((await self.client.put(f"/api/v1/quizzes/{self.quiz.id}/questions/{self.question.id}", json={"text": "Updated?"})).status_code, 200)

        # Non-enrolled trainer: blocked (404) on all quiz & question operations
        self._as(self.other_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}")).status_code, 404)
        self.assertEqual((await self.client.put(f"/api/v1/quizzes/{self.quiz.id}", json={"title": "Hijack"})).status_code, 404)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{self.quiz.id}/publish")).status_code, 404)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}/export")).status_code, 404)
        self.assertEqual((await self.client.delete(f"/api/v1/quizzes/{self.quiz.id}")).status_code, 404)

        # Enrolled learner: draft hidden in list, 403 on management/export
        self._as(self.enrolled_learner)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course.id}/quizzes")).json()["total"], 0)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}")).status_code, 403)
        self.assertEqual((await self.client.post(f"/api/v1/quizzes/{self.quiz.id}/publish")).status_code, 403)

    async def test_attempts_and_results_authorization_actual_policy(self):
        # Owner trainer: allowed
        self._as(self.owner_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}/attempts")).status_code, 200)
        self.assertEqual((await self.client.get(f"/api/v1/attempts/{self.attempt.id}")).status_code, 200)

        # Enrolled NON-OWNER trainer: CURRENT BEHAVIOR allows viewing attempts & results!
        self._as(self.enrolled_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}/attempts")).status_code, 200)
        self.assertEqual((await self.client.get(f"/api/v1/attempts/{self.attempt.id}")).status_code, 200)

        # Non-enrolled trainer: blocked (404)
        self._as(self.other_trainer)
        self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}/attempts")).status_code, 404)
        self.assertEqual((await self.client.get(f"/api/v1/attempts/{self.attempt.id}")).status_code, 404)

        # Learner privacy: owner sees own, other learner gets 404
        self._as(self.enrolled_learner)
        self.assertEqual((await self.client.get(f"/api/v1/attempts/{self.attempt.id}")).status_code, 200)
        self.assertEqual((await self.client.get("/api/v1/me/attempts")).json()["total"], 1)
        self._as(self.other_learner)
        self.assertEqual((await self.client.get(f"/api/v1/attempts/{self.attempt.id}")).status_code, 404)
        self.assertEqual((await self.client.get("/api/v1/me/attempts")).json()["total"], 0)

        # Admin & Super Admin: allowed
        for privileged in (self.admin, self.super_admin):
            self._as(privileged)
            self.assertEqual((await self.client.get(f"/api/v1/quizzes/{self.quiz.id}/attempts")).status_code, 200)
            self.assertEqual((await self.client.get(f"/api/v1/attempts/{self.attempt.id}")).status_code, 200)


if __name__ == "__main__":
    unittest.main()
