import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.job import AIJob
from app.services import job_service


class _JobMemDB:
    def __init__(self, jobs):
        self.jobs = jobs

    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, _obj): pass


class TestJobsAndWorkerLogic(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_id = uuid.uuid4()
        self.admin = CurrentUser(id=uuid.uuid4(), email="ad@t.io", full_name="Admin", role="admin", organisation=self.org_id)
        self.owner = CurrentUser(id=uuid.uuid4(), email="ow@t.io", full_name="Owner", role="trainer", organisation=self.org_id)
        self.other = CurrentUser(id=uuid.uuid4(), email="ot@t.io", full_name="Other", role="trainer", organisation=self.org_id)

        self.jobs: list[AIJob] = []
        self.db = _JobMemDB(self.jobs)

        async def create_rec(db, job_type, payload, course_id=None, created_by=None, max_attempts=3):
            now = datetime.now(timezone.utc)
            job = AIJob(id=uuid.uuid4(), type=job_type, status="queued", payload=payload, course_id=course_id,
                        created_by=created_by, attempts=0, max_attempts=max_attempts, run_after=now,
                        created_at=now, updated_at=now)
            self.jobs.append(job)
            return job

        async def get_by_id(db, jid):
            return next((j for j in self.jobs if j.id == jid), None)

        async def find_stuck(db, timeout_minutes=10):
            cutoff = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
            return [j for j in self.jobs if j.status == "running" and j.locked_at and j.locked_at < cutoff]

        self._patches = [
            patch.object(job_service, "create_job_record", create_rec),
            patch.object(job_service, "get_job_by_id", get_by_id),
            patch.object(job_service, "find_stuck_jobs", find_stuck),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)

        async def fake_db():
            yield self.db

        app.dependency_overrides[get_db] = fake_db
        self._set_user(self.owner)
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

    async def test_enqueue_status_rbac_retry_and_stuck_recovery(self):
        # Unsupported job type rejected
        with self.assertRaises(ValueError):
            await job_service.enqueue_job(self.db, "bad_type", {})

        # Valid enqueue
        job = await job_service.enqueue_job(self.db, "quiz_generation", {"k": "v"}, created_by=self.owner.id, max_attempts=3)
        self.assertEqual(job.status, "queued")

        # Owner & Admin can view; other trainer gets 404
        r_owner = await self.client.get(f"/api/v1/jobs/{job.id}")
        self.assertEqual(r_owner.status_code, 200)
        self._set_user(self.admin)
        self.assertEqual((await self.client.get(f"/api/v1/jobs/{job.id}")).status_code, 200)
        self._set_user(self.other)
        self.assertEqual((await self.client.get(f"/api/v1/jobs/{job.id}")).status_code, 404)

        # Retry backoff until max_attempts -> failed
        job.attempts = 1
        j1 = await job_service.mark_job_failed_or_retry(self.db, job.id, "temp err", base_delay_seconds=5)
        self.assertEqual(j1.status, "queued")
        self.assertIsNotNone(j1.error)

        job.attempts = 3
        j_final = await job_service.mark_job_failed_or_retry(self.db, job.id, "fatal err", base_delay_seconds=5)
        self.assertEqual(j_final.status, "failed")

        # Success marks succeeded & clears error/lock
        job2 = await job_service.enqueue_job(self.db, "ingest", {"document_id": "x"}, created_by=self.owner.id)
        job2.locked_by = "worker-1"
        job2.locked_at = datetime.now(timezone.utc)
        j_ok = await job_service.mark_job_succeeded(self.db, job2.id, {"chunk_count": 4})
        self.assertEqual(j_ok.status, "succeeded")
        self.assertIsNone(j_ok.locked_by)
        self.assertEqual(j_ok.result, {"chunk_count": 4})

        # Stuck job recovery (>10 min running)
        stuck = await job_service.enqueue_job(self.db, "grading", {"submission_id": "s"}, created_by=self.owner.id)
        stuck.status = "running"
        stuck.attempts = 1
        stuck.locked_by = "dead-worker"
        stuck.locked_at = datetime.now(timezone.utc) - timedelta(minutes=15)
        recovered = await job_service.requeue_stuck_jobs(self.db, timeout_minutes=10)
        self.assertEqual(recovered, 1)
        self.assertEqual(stuck.status, "queued")
        self.assertIsNone(stuck.locked_by)


if __name__ == "__main__":
    unittest.main()
