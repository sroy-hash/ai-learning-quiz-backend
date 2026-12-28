import unittest
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.assignment import Assignment, AssignmentCriterion, Submission, SubmissionScore
from app.models.job import AIJob
from app.services import assignment_service


class _AsgnMemDB:
    def __init__(self, assignments, criteria, submissions, scores):
        self.assignments = assignments
        self.criteria = criteria
        self.submissions = submissions
        self.scores = scores

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, Assignment):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.assignments.append(obj)
        elif isinstance(obj, AssignmentCriterion):
            self.criteria.append(obj)
        elif isinstance(obj, Submission):
            obj.submitted_at = getattr(obj, "submitted_at", None) or now
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.submissions.append(obj)
        elif isinstance(obj, SubmissionScore):
            self.scores.append(obj)

    async def flush(self): pass
    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, _obj): pass


class TestAssignmentsSubmissionsGrading(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_id = uuid.uuid4()
        self.course_id = uuid.uuid4()
        self.trainer = CurrentUser(id=uuid.uuid4(), email="tr@t.io", full_name="Trainer", role="trainer", organisation=self.org_id)
        self.learner = CurrentUser(id=uuid.uuid4(), email="lr@t.io", full_name="Learner", role="learner", organisation=self.org_id)

        self.assignments: list[Assignment] = []
        self.criteria: list[AssignmentCriterion] = []
        self.submissions: list[Submission] = []
        self.scores: list[SubmissionScore] = []
        self.jobs: list[AIJob] = []
        self.db = _AsgnMemDB(self.assignments, self.criteria, self.submissions, self.scores)

        async def ensure_access(_db, cid, _u, message="Course not found."):
            if cid != self.course_id:
                from app.core.errors import not_found
                raise not_found(message)

        async def c_exists(_db, cid):
            return cid == self.course_id

        async def enrolled(_db, cid, uid):
            return cid == self.course_id and uid == self.learner.id

        async def get_asgn(_db, aid):
            return next((a for a in self.assignments if a.id == aid), None)

        async def list_asgn(_db, cid, status_filter, page, page_size):
            rows = [a for a in self.assignments if a.course_id == cid and (not status_filter or a.status == status_filter)]
            return rows, len(rows)

        async def list_crit(_db, aid):
            return [c for c in self.criteria if c.assignment_id == aid]

        async def get_existing_sub(_db, aid, uid):
            return next((s for s in self.submissions if s.assignment_id == aid and s.user_id == uid), None)

        async def get_sub(_db, sid):
            return next((s for s in self.submissions if s.id == sid), None)

        async def list_subs(_db, aid, page, page_size):
            rows = [s for s in self.submissions if s.assignment_id == aid]
            return [(s, "Learner") for s in rows], len(rows)

        async def list_scores(_db, sids):
            s = set(sids)
            return [sc for sc in self.scores if sc.submission_id in s]

        async def fake_enqueue(db, job_type, payload, course_id=None, created_by=None, max_attempts=3, commit=True):
            now = datetime.now(timezone.utc)
            job = AIJob(id=uuid.uuid4(), type=job_type, status="queued", payload=payload, course_id=course_id,
                        created_by=created_by, attempts=0, max_attempts=max_attempts, run_after=now,
                        created_at=now, updated_at=now)
            self.jobs.append(job)
            return job

        self._patches = [
            patch.object(assignment_service, "ensure_course_access", ensure_access),
            patch.object(assignment_service, "course_exists", c_exists),
            patch.object(assignment_service, "is_user_enrolled", enrolled),
            patch.object(assignment_service, "get_assignment_by_id", get_asgn),
            patch.object(assignment_service, "list_assignments", list_asgn),
            patch.object(assignment_service, "list_criteria_for_assignment", list_crit),
            patch.object(assignment_service, "get_existing_submission", get_existing_sub),
            patch.object(assignment_service, "get_submission_by_id", get_sub),
            patch.object(assignment_service, "list_submissions_for_assignment", list_subs),
            patch.object(assignment_service, "list_scores_for_submissions", list_scores),
            patch.object(assignment_service, "enqueue_job", fake_enqueue),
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

    async def test_assignment_generate_publish_submit_and_grade_override(self):
        # 1. Generate assignment -> 202 job
        gen = await self.client.post(f"/api/v1/courses/{self.course_id}/assignments/generate",
                                     json={"topic_ids": [], "task_count": 2})
        self.assertEqual(gen.status_code, 202)
        self.assertEqual(gen.json()["type"], "assignment_generation")

        # 2. Create draft assignment with secret model_answer and criterion
        due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        cr = await self.client.post(f"/api/v1/courses/{self.course_id}/assignments", json={
            "title": "API Design Essay",
            "instructions": "Explain REST principles.",
            "model_answer": "SECRET_MARKING_GUIDE",
            "due_at": due,
            "criteria": [{"name": "Clarity", "max_marks": 10}],
        })
        self.assertEqual(cr.status_code, 201)
        aid = cr.json()["id"]
        self.assertEqual(cr.json()["model_answer"], "SECRET_MARKING_GUIDE")

        # Update draft
        upd = await self.client.put(f"/api/v1/assignments/{aid}", json={"title": "REST Essay"})
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["title"], "REST Essay")

        # Learner cannot see draft
        self._set_user(self.learner)
        self.assertEqual((await self.client.get(f"/api/v1/assignments/{aid}")).status_code, 404)

        # Publish assignment
        self._set_user(self.trainer)
        pub = await self.client.post(f"/api/v1/assignments/{aid}/publish")
        self.assertEqual(pub.status_code, 200)
        self.assertEqual(pub.json()["status"], "published")

        # Learner sees published assignment WITHOUT model_answer!
        self._set_user(self.learner)
        det = await self.client.get(f"/api/v1/assignments/{aid}")
        self.assertEqual(det.status_code, 200)
        self.assertIsNone(det.json()["model_answer"])

        # Submit assignment -> 201 + grading job queued
        sub = await self.client.post(f"/api/v1/assignments/{aid}/submissions", json={"text_answer": "My REST essay."})
        self.assertEqual(sub.status_code, 201)
        sid = sub.json()["id"]
        self.assertEqual(sub.json()["grading_job_id"], str(self.jobs[-1].id))
        self.assertEqual(self.jobs[-1].type, "grading")

        # Duplicate submission -> 409
        self.assertEqual((await self.client.post(f"/api/v1/assignments/{aid}/submissions", json={"text_answer": "Dup"})).status_code, 409)

        # Trainer lists submissions & overrides grade
        self._set_user(self.trainer)
        lst = await self.client.get(f"/api/v1/assignments/{aid}/submissions")
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(lst.json()["total"], 1)

        graded = await self.client.patch(f"/api/v1/submissions/{sid}/grade", json={
            "final_marks": 9.5, "feedback": "Well structured!",
        })
        self.assertEqual(graded.status_code, 200)
        self.assertEqual(Decimal(str(graded.json()["final_marks"])), Decimal("9.5"))
        self.assertEqual(graded.json()["feedback"], "Well structured!")


if __name__ == "__main__":
    unittest.main()
