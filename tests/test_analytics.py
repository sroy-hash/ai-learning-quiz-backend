import unittest
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.attempt import Attempt
from app.models.quiz import Quiz
from app.models.usage import UsageEvent
from app.services import analytics_service


class _NoopDB:
    pass


class TestAnalyticsHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        now = datetime.now(timezone.utc)
        self.org_id = uuid.uuid4()
        self.course_id = uuid.uuid4()
        self.quiz_id = uuid.uuid4()
        self.admin = CurrentUser(id=uuid.uuid4(), email="ad@t.io", full_name="Admin", role="admin", organisation=self.org_id)
        self.trainer = CurrentUser(id=uuid.uuid4(), email="tr@t.io", full_name="Trainer", role="trainer", organisation=self.org_id)
        self.learner = CurrentUser(id=uuid.uuid4(), email="lr@t.io", full_name="Learner", role="learner", organisation=self.org_id)

        self.quiz = Quiz(
            id=self.quiz_id, course_id=self.course_id, title="Stats Quiz",
            difficulty="medium", status="published", created_at=now, updated_at=now,
        )
        # Scores: 6, 8, 10 -> mean=8.0, min=6.0, max=10.0, pop std_dev=sqrt((4+0+4)/3)=1.633
        self.attempts = [
            Attempt(id=uuid.uuid4(), quiz_id=self.quiz_id, user_id=uuid.uuid4(), status="submitted",
                    score=Decimal("6.0"), max_score=Decimal("10.0"), started_at=now, submitted_at=now),
            Attempt(id=uuid.uuid4(), quiz_id=self.quiz_id, user_id=uuid.uuid4(), status="submitted",
                    score=Decimal("8.0"), max_score=Decimal("10.0"), started_at=now, submitted_at=now),
            Attempt(id=uuid.uuid4(), quiz_id=self.quiz_id, user_id=self.learner.id, status="submitted",
                    score=Decimal("10.0"), max_score=Decimal("10.0"), started_at=now, submitted_at=now),
        ]
        self.usage_events = [
            UsageEvent(
                id=uuid.uuid4(), kind="quiz_generation", model="stub-local-v1",
                input_tokens=100, output_tokens=50, cost_usd=Decimal("0.01"),
                latency_ms=120, created_at=now,
            ),
            UsageEvent(
                id=uuid.uuid4(), kind="grading", model="stub-local-v1",
                input_tokens=200, output_tokens=100, cost_usd=Decimal("0.02"),
                latency_ms=200, created_at=now,
            ),
        ]

        async def get_quiz(_db, qid):
            return self.quiz if qid == self.quiz_id else None

        async def ensure_access(_db, cid, _u, message="Course not found."):
            if cid != self.course_id:
                from app.core.errors import not_found
                raise not_found(message)

        async def get_sub_att(_db, qid):
            return self.attempts if qid == self.quiz_id else []

        async def get_q_stats(_db, qid):
            return [
                {
                    "question_id": uuid.uuid4(),
                    "position": 1,
                    "text": "Hard Q",
                    "topic_id": None,
                    "total_answers": 3,
                    "wrong_answers": 2,
                    "wrong_answer_rate": 0.6667,
                }
            ] if qid == self.quiz_id else []

        async def get_weak(_db, cid):
            return [
                {
                    "topic_id": uuid.uuid4(),
                    "topic_title": "Async",
                    "total_answers": 3,
                    "wrong_answers": 2,
                    "wrong_answer_rate": 0.6667,
                }
            ] if cid == self.course_id else []

        async def get_lr_att(_db, uid):
            return [(self.attempts[-1], self.quiz)] if uid == self.learner.id else []

        async def get_lr_weak(_db, uid):
            return []

        async def get_usage(_db, start_dt, end_dt):
            return self.usage_events

        self._patches = [
            patch.object(analytics_service, "get_quiz_by_id", get_quiz),
            patch.object(analytics_service, "ensure_course_access", ensure_access),
            patch.object(analytics_service, "get_submitted_attempts_for_quiz", get_sub_att),
            patch.object(analytics_service, "get_question_answer_stats_for_quiz", get_q_stats),
            patch.object(analytics_service, "get_weak_topics_for_course", get_weak),
            patch.object(analytics_service, "get_learner_attempts_with_quiz", get_lr_att),
            patch.object(analytics_service, "get_learner_weak_topics", get_lr_weak),
            patch.object(analytics_service, "get_usage_events_in_range", get_usage),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)

        async def fake_db():
            yield _NoopDB()

        app.dependency_overrides[get_db] = fake_db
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

    async def test_quiz_analytics_exact_math_and_empty_case(self):
        self._set_user(self.trainer)
        r = await self.client.get(f"/api/v1/analytics/quizzes/{self.quiz_id}")
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertEqual(b["attempt_count"], 3)
        self.assertEqual(b["average_score"], 8.0)
        self.assertEqual(b["min_score"], 6.0)
        self.assertEqual(b["max_score"], 10.0)
        self.assertAlmostEqual(b["score_std_dev"], 1.633, places=3)
        self.assertEqual(len(b["hardest_questions"]), 1)

        # Missing quiz -> 404
        self.assertEqual((await self.client.get(f"/api/v1/analytics/quizzes/{uuid.uuid4()}")).status_code, 404)

    async def test_course_weak_topics_learner_progress_and_usage(self):
        self._set_user(self.trainer)
        wt = await self.client.get(f"/api/v1/analytics/courses/{self.course_id}/weak-topics")
        self.assertEqual(wt.status_code, 200)
        self.assertEqual(len(wt.json()["topics"]), 1)
        self.assertEqual((await self.client.get(f"/api/v1/analytics/courses/{uuid.uuid4()}/weak-topics")).status_code, 404)

        # Learner progress
        self._set_user(self.learner)
        mp = await self.client.get("/api/v1/me/progress")
        self.assertEqual(mp.status_code, 200)
        self.assertEqual(mp.json()["submitted_attempts"], 1)

        # Usage analytics (admin only, month format validation)
        self._set_user(self.admin)
        self.assertEqual((await self.client.get("/api/v1/analytics/usage?month=bad")).status_code, 400)
        ua = await self.client.get("/api/v1/analytics/usage?month=2026-12")
        self.assertEqual(ua.status_code, 200)
        ub = ua.json()
        self.assertEqual(ub["total_input_tokens"], 300)
        self.assertEqual(ub["total_output_tokens"], 150)
        self.assertEqual(ub["total_events"], 2)
        self.assertAlmostEqual(float(ub["total_cost_usd"]), 0.03, places=4)


if __name__ == "__main__":
    unittest.main()
