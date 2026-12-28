import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.reference import Course, Enrollment, Topic, User
from app.services import course_service


class _MemoryDB:
    def __init__(self, courses, topics, enrollments):
        self.courses = courses
        self.topics = topics
        self.enrollments = enrollments
        self.commits = 0
        self.rollbacks = 0

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, Course):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.courses.append(obj)
        elif isinstance(obj, Topic):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.topics.append(obj)
        elif isinstance(obj, Enrollment):
            obj.enrolled_at = getattr(obj, "enrolled_at", None) or now
            self.enrollments.append(obj)

    async def delete(self, obj):
        for lst in (self.courses, self.topics, self.enrollments):
            if obj in lst:
                lst.remove(obj)

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1

    async def refresh(self, _obj):
        pass


class TestCoursesTopicsEnrollments(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        now = datetime.now(timezone.utc)
        self.org_id = uuid.uuid4()
        self.admin = CurrentUser(id=uuid.uuid4(), email="admin@t.io", full_name="Admin", role="admin", organisation=self.org_id)
        self.trainer = CurrentUser(id=uuid.uuid4(), email="tr@t.io", full_name="Trainer", role="trainer", organisation=self.org_id)
        self.learner = CurrentUser(id=uuid.uuid4(), email="lr@t.io", full_name="Learner", role="learner", organisation=self.org_id)
        self.learner2 = CurrentUser(id=uuid.uuid4(), email="lr2@t.io", full_name="Learner 2", role="learner", organisation=self.org_id)

        self.courses: list[Course] = []
        self.topics: list[Topic] = []
        self.enrollments: list[Enrollment] = []
        self.users = [
            User(id=self.learner.id, email=self.learner.email, password_hash="x", full_name=self.learner.full_name, role="learner", organisation=self.org_id, is_active=True, created_at=now, updated_at=now),
            User(id=self.learner2.id, email=self.learner2.email, password_hash="x", full_name=self.learner2.full_name, role="learner", organisation=self.org_id, is_active=True, created_at=now, updated_at=now),
        ]
        self.db = _MemoryDB(self.courses, self.topics, self.enrollments)

        async def ensure_access(_db, course_id, user, message="Course not found."):
            c = next((x for x in self.courses if x.id == course_id), None)
            if c is None:
                from app.core.errors import not_found
                raise not_found(message)
            if user.is_admin:
                return
            if user.role == "trainer" and c.created_by == user.id:
                return
            if any(e.course_id == course_id and e.user_id == user.id for e in self.enrollments):
                return
            from app.core.errors import not_found
            raise not_found(message)

        async def list_courses_fn(db, status_filter, search, scope_condition, page, page_size):
            rows = list(self.courses)
            if status_filter:
                rows = [c for c in rows if c.status == status_filter]
            if search:
                rows = [c for c in rows if search.lower() in c.title.lower()]
            if scope_condition is not None:
                # Filter by enrolled or created_by using active test user
                u = self._active_user
                if u.role == "trainer":
                    rows = [c for c in rows if c.created_by == u.id or any(e.course_id == c.id and e.user_id == u.id for e in self.enrollments)]
                else:
                    rows = [c for c in rows if any(e.course_id == c.id and e.user_id == u.id for e in self.enrollments)]
            start = (page - 1) * page_size
            return rows[start:start + page_size], len(rows)

        async def get_course(db, cid):
            return next((c for c in self.courses if c.id == cid), None)

        async def get_counts(db, cid):
            return {
                "topics": sum(1 for t in self.topics if t.course_id == cid),
                "documents": 0,
                "quizzes": 0,
                "assignments": 0,
                "enrollments": sum(1 for e in self.enrollments if e.course_id == cid),
            }

        async def list_topics(db, cid):
            return sorted([t for t in self.topics if t.course_id == cid], key=lambda x: x.position)

        async def next_pos(db, cid):
            ts = [t.position for t in self.topics if t.course_id == cid]
            return (max(ts) + 1) if ts else 1

        async def get_topic(db, tid):
            return next((t for t in self.topics if t.id == tid), None)

        async def get_enr(db, cid, uid):
            return next((e for e in self.enrollments if e.course_id == cid and e.user_id == uid), None)

        async def list_enr(db, cid, page, page_size):
            rows = [e for e in self.enrollments if e.course_id == cid]
            umap = {u.id: u for u in self.users}
            out = [(e, umap[e.user_id].full_name, umap[e.user_id].email) for e in rows]
            start = (page - 1) * page_size
            return out[start:start + page_size], len(out)

        async def list_learners(db):
            return [u for u in self.users if u.role == "learner" and u.is_active]

        async def list_by_ids(db, ids):
            s = set(ids)
            return [u for u in self.users if u.id in s]

        self._patches = [
            patch.object(course_service, "ensure_course_access", ensure_access),
            patch.object(course_service, "list_courses", list_courses_fn),
            patch.object(course_service, "get_course_by_id", get_course),
            patch.object(course_service, "get_course_counts", get_counts),
            patch.object(course_service, "list_topics_for_course", list_topics),
            patch.object(course_service, "get_next_topic_position", next_pos),
            patch.object(course_service, "get_topic_by_id", get_topic),
            patch.object(course_service, "get_enrollment", get_enr),
            patch.object(course_service, "list_enrollments_for_course", list_enr),
            patch.object(course_service, "list_active_learners", list_learners),
            patch.object(course_service, "list_users_by_ids", list_by_ids),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)

        async def fake_db():
            yield self.db

        app.dependency_overrides[get_db] = fake_db
        self._active_user = self.trainer
        self._set_user(self.trainer)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._patches:
            p.stop()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_ov)

    def _set_user(self, u: CurrentUser):
        self._active_user = u

        async def _cu():
            return u

        app.dependency_overrides[get_current_user] = _cu

    async def test_full_course_topic_enrollment_lifecycle(self):
        # Create course as trainer
        r = await self.client.post("/api/v1/courses", json={"title": "Python 101", "description": "Basics"})
        self.assertEqual(r.status_code, 201)
        cid = r.json()["id"]

        # Create topics (auto position 1, 2)
        t1 = await self.client.post(f"/api/v1/courses/{cid}/topics", json={"title": "Variables"})
        t2 = await self.client.post(f"/api/v1/courses/{cid}/topics", json={"title": "Loops"})
        self.assertEqual(t1.status_code, 201)
        self.assertEqual(t2.status_code, 201)
        self.assertEqual(t1.json()["position"], 1)
        self.assertEqual(t2.json()["position"], 2)

        # Update topic
        ut = await self.client.patch(f"/api/v1/topics/{t1.json()['id']}", json={"title": "Variables & Types"})
        self.assertEqual(ut.status_code, 200)
        self.assertEqual(ut.json()["title"], "Variables & Types")

        # Update course & verify detail counts
        uc = await self.client.patch(f"/api/v1/courses/{cid}", json={"status": "active", "title": "Python Basics"})
        self.assertEqual(uc.status_code, 200)
        detail = await self.client.get(f"/api/v1/courses/{cid}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["counts"]["topics"], 2)

        # Invalid status filter -> 400
        self.assertEqual((await self.client.get("/api/v1/courses?status=invalid")).status_code, 400)

        # Unenrolled learner cannot view course (404)
        self._set_user(self.learner)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{cid}")).status_code, 404)
        self.assertEqual((await self.client.get("/api/v1/courses")).json()["total"], 0)

        # Enroll learner1 by ID, then test duplicate handling & all_learners
        self._set_user(self.trainer)
        e1 = await self.client.post(f"/api/v1/courses/{cid}/enrollments", json={"user_ids": [str(self.learner.id)]})
        self.assertEqual(e1.status_code, 201)
        self.assertEqual(len(e1.json()), 1)

        # Duplicate enroll raises 409 Conflict
        e_dup = await self.client.post(f"/api/v1/courses/{cid}/enrollments", json={"user_ids": [str(self.learner.id)]})
        self.assertEqual(e_dup.status_code, 409)

        # Enroll all learners adds learner2
        e_all = await self.client.post(f"/api/v1/courses/{cid}/enrollments", json={"all_learners": True})
        self.assertEqual(e_all.status_code, 201)
        self.assertEqual(len(e_all.json()), 1)

        # Now learner1 can view course & topics
        self._set_user(self.learner)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{cid}")).status_code, 200)
        self.assertEqual(len((await self.client.get(f"/api/v1/courses/{cid}/topics")).json()), 2)

        # Remove enrollment, delete topic, delete course as trainer
        self._set_user(self.trainer)
        self.assertEqual((await self.client.delete(f"/api/v1/courses/{cid}/enrollments/{self.learner.id}")).status_code, 204)
        self.assertEqual((await self.client.delete(f"/api/v1/courses/{cid}/enrollments/{self.learner.id}")).status_code, 404)
        self.assertEqual((await self.client.delete(f"/api/v1/topics/{t2.json()['id']}")).status_code, 204)
        self.assertEqual((await self.client.delete(f"/api/v1/courses/{cid}")).status_code, 204)
        self.assertEqual((await self.client.get(f"/api/v1/courses/{cid}")).status_code, 404)

    async def test_enrollment_validation_and_trainer_scope(self):
        # Admin creates a course; another trainer shouldn't be able to modify it
        self._set_user(self.admin)
        c = await self.client.post("/api/v1/courses", json={"title": "Admin Course"})
        cid = c.json()["id"]

        # Invalid enrollment request (neither user_ids nor all_learners)
        bad = await self.client.post(f"/api/v1/courses/{cid}/enrollments", json={})
        self.assertIn(bad.status_code, (400, 422))

        # Other trainer denied via course scope (404)
        self._set_user(self.trainer)
        self.assertEqual((await self.client.patch(f"/api/v1/courses/{cid}", json={"title": "Hijack"})).status_code, 404)
        self.assertEqual((await self.client.delete(f"/api/v1/courses/{cid}")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
