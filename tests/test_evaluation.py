import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.evaluation import EvalCase, EvaluationResult, EvaluationRun
from app.models.job import AIJob
from app.services import evaluation_service


class _EvalMemDB:
    def __init__(self, cases, runs, results):
        self.cases = cases
        self.runs = runs
        self.results = results

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, EvalCase):
            obj.created_at = getattr(obj, "created_at", None) or now
            self.cases.append(obj)
        elif isinstance(obj, EvaluationRun):
            obj.created_at = getattr(obj, "created_at", None) or now
            self.runs.append(obj)
        elif isinstance(obj, EvaluationResult):
            self.results.append(obj)

    async def flush(self): pass
    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, _obj): pass


class TestEvaluationEndpoints(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_id = uuid.uuid4()
        self.course_id = uuid.uuid4()
        self.admin = CurrentUser(id=uuid.uuid4(), email="ad@t.io", full_name="Admin", role="admin", organisation=self.org_id)
        self.trainer = CurrentUser(id=uuid.uuid4(), email="tr@t.io", full_name="Trainer", role="trainer", organisation=self.org_id)

        self.cases: list[EvalCase] = []
        self.runs: list[EvaluationRun] = []
        self.results: list[EvaluationResult] = []
        self.jobs: list[AIJob] = []
        self.db = _EvalMemDB(self.cases, self.runs, self.results)

        async def ensure_access(_db, cid, _u, message="Course not found."):
            if cid != self.course_id:
                from app.core.errors import not_found
                raise not_found(message)

        async def c_exists(_db, cid):
            return cid == self.course_id

        async def list_cases(_db, cid, page, page_size):
            rows = [c for c in self.cases if c.course_id == cid]
            return rows, len(rows)

        async def list_runs(_db, cid, status_filter, page, page_size):
            rows = [r for r in self.runs if (not cid or r.course_id == cid) and (not status_filter or r.status == status_filter)]
            return rows, len(rows)

        async def get_run(_db, rid):
            return next((r for r in self.runs if r.id == rid), None)

        async def list_res(_db, rid):
            return [x for x in self.results if x.run_id == rid]

        async def fake_enqueue(db, job_type, payload, course_id=None, created_by=None, max_attempts=3, commit=True):
            now = datetime.now(timezone.utc)
            job = AIJob(id=uuid.uuid4(), type=job_type, status="queued", payload=payload, course_id=course_id,
                        created_by=created_by, attempts=0, max_attempts=max_attempts, run_after=now,
                        created_at=now, updated_at=now)
            self.jobs.append(job)
            return job

        self._patches = [
            patch.object(evaluation_service, "ensure_course_access", ensure_access),
            patch.object(evaluation_service, "course_exists", c_exists),
            patch.object(evaluation_service, "list_eval_cases", list_cases),
            patch.object(evaluation_service, "list_evaluation_runs", list_runs),
            patch.object(evaluation_service, "get_evaluation_run_by_id", get_run),
            patch.object(evaluation_service, "list_results_for_run", list_res),
            patch.object(evaluation_service, "enqueue_job", fake_enqueue),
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

    async def test_eval_cases_trigger_run_list_and_detail(self):
        # Trainer creates & lists eval cases
        cr = await self.client.post(f"/api/v1/courses/{self.course_id}/eval-cases", json={
            "question": "What is FastAPI?",
            "reference_answer": "A modern async Python web framework.",
        })
        self.assertEqual(cr.status_code, 201)
        lst = await self.client.get(f"/api/v1/courses/{self.course_id}/eval-cases")
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(lst.json()["total"], 1)

        # Trainer cannot trigger evaluation run (403)
        self.assertEqual((await self.client.post(f"/api/v1/courses/{self.course_id}/evaluations", json={"config": {}})).status_code, 403)

        # Admin triggers evaluation run -> 202 job
        self._set_user(self.admin)
        run_job = await self.client.post(f"/api/v1/courses/{self.course_id}/evaluations", json={"config": {"top_k": 5}})
        self.assertEqual(run_job.status_code, 202)
        self.assertEqual(run_job.json()["type"], "evaluation")
        run_id = self.runs[-1].id

        # Invalid status filter -> 400
        self.assertEqual((await self.client.get("/api/v1/evaluations?status=bogus")).status_code, 400)

        # List & get detail
        ev_lst = await self.client.get("/api/v1/evaluations")
        self.assertEqual(ev_lst.status_code, 200)
        self.assertEqual(ev_lst.json()["total"], 1)
        ev_det = await self.client.get(f"/api/v1/evaluations/{run_id}")
        self.assertEqual(ev_det.status_code, 200)
        self.assertEqual(ev_det.json()["id"], str(run_id))

        # Missing course & missing run -> 404
        missing = uuid.uuid4()
        self.assertEqual((await self.client.post(f"/api/v1/courses/{missing}/evaluations", json={"config": {}})).status_code, 404)
        self.assertEqual((await self.client.get(f"/api/v1/evaluations/{missing}")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
