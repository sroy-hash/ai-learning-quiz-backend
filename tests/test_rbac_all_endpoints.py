import re
import unittest
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import jwt

from app.core.auth import CurrentUser, get_current_user
from app.core.config import settings
from app.db.dependencies import get_db
from app.main import fastapi_app as app


# Complete RBAC matrix for all 78 protected operations:
# (method, concrete_path, path_with_bad_uuid_or_None, allowed_roles)
DUMMY_UUID = "00000000-0000-0000-0000-000000000001"
ALL = {"super_admin", "admin", "trainer", "learner"}
STAFF = {"super_admin", "admin", "trainer"}
ADMINS = {"super_admin", "admin"}
SUPER = {"super_admin"}
LEARNER = {"learner"}

PROTECTED_ENDPOINTS = [
    # Auth & Users & Invitations
    ("POST", "/api/v1/auth/logout", None, ALL),
    ("GET", "/api/v1/auth/me", None, ALL),
    ("PATCH", f"/api/v1/users/{DUMMY_UUID}/role", "/api/v1/users/not-a-uuid/role", ADMINS),
    ("GET", "/api/v1/users", None, ADMINS),
    ("DELETE", f"/api/v1/users/{DUMMY_UUID}", "/api/v1/users/not-a-uuid", ADMINS),
    ("POST", "/api/v1/invitations", None, ADMINS),
    ("GET", "/api/v1/invitations", None, ADMINS),
    ("DELETE", f"/api/v1/invitations/{DUMMY_UUID}", "/api/v1/invitations/not-a-uuid", ADMINS),
    # Organizations (super_admin only)
    ("POST", "/api/v1/organizations", None, SUPER),
    ("GET", "/api/v1/organizations", None, SUPER),
    ("GET", f"/api/v1/organizations/{DUMMY_UUID}", "/api/v1/organizations/not-a-uuid", SUPER),
    ("PATCH", f"/api/v1/organizations/{DUMMY_UUID}", "/api/v1/organizations/not-a-uuid", SUPER),
    ("DELETE", f"/api/v1/organizations/{DUMMY_UUID}", "/api/v1/organizations/not-a-uuid", SUPER),
    # Courses, Topics, Enrollments
    ("GET", "/api/v1/courses", None, ALL),
    ("POST", "/api/v1/courses", None, STAFF),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}", "/api/v1/courses/not-a-uuid", ALL),
    ("PATCH", f"/api/v1/courses/{DUMMY_UUID}", "/api/v1/courses/not-a-uuid", STAFF),
    ("DELETE", f"/api/v1/courses/{DUMMY_UUID}", "/api/v1/courses/not-a-uuid", STAFF),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/topics", "/api/v1/courses/not-a-uuid/topics", ALL),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/topics", "/api/v1/courses/not-a-uuid/topics", STAFF),
    ("PATCH", f"/api/v1/topics/{DUMMY_UUID}", "/api/v1/topics/not-a-uuid", STAFF),
    ("DELETE", f"/api/v1/topics/{DUMMY_UUID}", "/api/v1/topics/not-a-uuid", STAFF),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/enrollments", "/api/v1/courses/not-a-uuid/enrollments", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/enrollments", "/api/v1/courses/not-a-uuid/enrollments", STAFF),
    ("DELETE", f"/api/v1/courses/{DUMMY_UUID}/enrollments/{DUMMY_UUID}", "/api/v1/courses/not-a-uuid/enrollments/bad", STAFF),
    # Documents
    ("POST", "/api/v1/documents/upload", None, STAFF),
    ("GET", "/api/v1/documents/", None, STAFF),
    ("GET", f"/api/v1/documents/{DUMMY_UUID}", "/api/v1/documents/not-a-uuid", STAFF),
    ("GET", f"/api/v1/documents/{DUMMY_UUID}/status", "/api/v1/documents/not-a-uuid/status", STAFF),
    ("DELETE", f"/api/v1/documents/{DUMMY_UUID}", "/api/v1/documents/not-a-uuid", STAFF),
    ("POST", f"/api/v1/documents/{DUMMY_UUID}/retry", "/api/v1/documents/not-a-uuid/retry", STAFF),
    ("GET", f"/api/v1/documents/{DUMMY_UUID}/chunks", "/api/v1/documents/not-a-uuid/chunks", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/documents", "/api/v1/courses/not-a-uuid/documents", STAFF),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/documents", "/api/v1/courses/not-a-uuid/documents", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/search", "/api/v1/courses/not-a-uuid/search", STAFF),
    # Jobs
    ("GET", f"/api/v1/jobs/{DUMMY_UUID}", "/api/v1/jobs/not-a-uuid", ALL),
    # Quizzes & Questions
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/quizzes/generate", "/api/v1/courses/not-a-uuid/quizzes/generate", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/quizzes", "/api/v1/courses/not-a-uuid/quizzes", STAFF),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/quizzes", "/api/v1/courses/not-a-uuid/quizzes", ALL),
    ("GET", f"/api/v1/quizzes/{DUMMY_UUID}", "/api/v1/quizzes/not-a-uuid", STAFF),
    ("PUT", f"/api/v1/quizzes/{DUMMY_UUID}", "/api/v1/quizzes/not-a-uuid", STAFF),
    ("DELETE", f"/api/v1/quizzes/{DUMMY_UUID}", "/api/v1/quizzes/not-a-uuid", STAFF),
    ("POST", f"/api/v1/quizzes/{DUMMY_UUID}/questions", "/api/v1/quizzes/not-a-uuid/questions", STAFF),
    ("PUT", f"/api/v1/quizzes/{DUMMY_UUID}/questions/{DUMMY_UUID}", "/api/v1/quizzes/not-a-uuid/questions/bad", STAFF),
    ("DELETE", f"/api/v1/quizzes/{DUMMY_UUID}/questions/{DUMMY_UUID}", "/api/v1/quizzes/not-a-uuid/questions/bad", STAFF),
    ("POST", f"/api/v1/quizzes/{DUMMY_UUID}/questions/{DUMMY_UUID}/regenerate", "/api/v1/quizzes/not-a-uuid/questions/bad/regenerate", STAFF),
    ("POST", f"/api/v1/quizzes/{DUMMY_UUID}/publish", "/api/v1/quizzes/not-a-uuid/publish", STAFF),
    ("POST", f"/api/v1/quizzes/{DUMMY_UUID}/unpublish", "/api/v1/quizzes/not-a-uuid/unpublish", STAFF),
    ("GET", f"/api/v1/quizzes/{DUMMY_UUID}/export", "/api/v1/quizzes/not-a-uuid/export", STAFF),
    # Attempts
    ("POST", f"/api/v1/quizzes/{DUMMY_UUID}/attempts", "/api/v1/quizzes/not-a-uuid/attempts", LEARNER),
    ("PUT", f"/api/v1/attempts/{DUMMY_UUID}/answers", "/api/v1/attempts/not-a-uuid/answers", LEARNER),
    ("POST", f"/api/v1/attempts/{DUMMY_UUID}/submit", "/api/v1/attempts/not-a-uuid/submit", LEARNER),
    ("GET", f"/api/v1/attempts/{DUMMY_UUID}", "/api/v1/attempts/not-a-uuid", ALL),
    ("GET", f"/api/v1/quizzes/{DUMMY_UUID}/attempts", "/api/v1/quizzes/not-a-uuid/attempts", STAFF),
    ("GET", "/api/v1/me/attempts", None, LEARNER),
    # Assignments
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/assignments/generate", "/api/v1/courses/not-a-uuid/assignments/generate", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/assignments", "/api/v1/courses/not-a-uuid/assignments", STAFF),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/assignments", "/api/v1/courses/not-a-uuid/assignments", ALL),
    ("GET", f"/api/v1/assignments/{DUMMY_UUID}", "/api/v1/assignments/not-a-uuid", ALL),
    ("PUT", f"/api/v1/assignments/{DUMMY_UUID}", "/api/v1/assignments/not-a-uuid", STAFF),
    ("POST", f"/api/v1/assignments/{DUMMY_UUID}/publish", "/api/v1/assignments/not-a-uuid/publish", STAFF),
    ("POST", f"/api/v1/assignments/{DUMMY_UUID}/submissions", "/api/v1/assignments/not-a-uuid/submissions", LEARNER),
    ("GET", f"/api/v1/assignments/{DUMMY_UUID}/submissions", "/api/v1/assignments/not-a-uuid/submissions", STAFF),
    ("PATCH", f"/api/v1/submissions/{DUMMY_UUID}/grade", "/api/v1/submissions/not-a-uuid/grade", STAFF),
    # Tutor
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/tutor/conversations", "/api/v1/courses/not-a-uuid/tutor/conversations", ALL),
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/tutor/conversations", "/api/v1/courses/not-a-uuid/tutor/conversations", ALL),
    ("GET", f"/api/v1/tutor/conversations/{DUMMY_UUID}", "/api/v1/tutor/conversations/not-a-uuid", ALL),
    ("POST", f"/api/v1/tutor/conversations/{DUMMY_UUID}/messages", "/api/v1/tutor/conversations/not-a-uuid/messages", ALL),
    ("DELETE", f"/api/v1/tutor/conversations/{DUMMY_UUID}", "/api/v1/tutor/conversations/not-a-uuid", ALL),
    # Analytics
    ("GET", f"/api/v1/analytics/quizzes/{DUMMY_UUID}", "/api/v1/analytics/quizzes/not-a-uuid", STAFF),
    ("GET", f"/api/v1/analytics/courses/{DUMMY_UUID}/weak-topics", "/api/v1/analytics/courses/not-a-uuid/weak-topics", STAFF),
    ("GET", "/api/v1/me/progress", None, LEARNER),
    ("GET", "/api/v1/analytics/usage", None, ADMINS),
    # Evaluation
    ("GET", f"/api/v1/courses/{DUMMY_UUID}/eval-cases", "/api/v1/courses/not-a-uuid/eval-cases", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/eval-cases", "/api/v1/courses/not-a-uuid/eval-cases", STAFF),
    ("POST", f"/api/v1/courses/{DUMMY_UUID}/evaluations", "/api/v1/courses/not-a-uuid/evaluations", ADMINS),
    ("GET", "/api/v1/evaluations", None, ADMINS),
    ("GET", f"/api/v1/evaluations/{DUMMY_UUID}", "/api/v1/evaluations/not-a-uuid", ADMINS),
]


class _NoopDB:
    async def execute(self, *args, **kwargs):
        raise AssertionError("DB should not be touched for 401/403/422 guards")


class TestRBACMatrixAllProtectedEndpoints(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._old_overrides = dict(app.dependency_overrides)

        async def _fake_db():
            yield _NoopDB()

        app.dependency_overrides[get_db] = _fake_db
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_overrides)

    def _set_role(self, role: str):
        async def _cu():
            return CurrentUser(
                id=uuid.uuid4(),
                email=f"{role}@test.local",
                full_name=role,
                role=role,
                organisation=uuid.uuid4(),
                is_active=True,
            )

        app.dependency_overrides[get_current_user] = _cu

    def test_matrix_covers_all_78_protected_routes(self):
        self.assertEqual(len(PROTECTED_ENDPOINTS), 78)

    async def test_unauthenticated_rejected_on_all_78(self):
        app.dependency_overrides.pop(get_current_user, None)
        failures = []
        for method, path, _bad, _allowed in PROTECTED_ENDPOINTS:
            r = await self.client.request(method, path)
            if r.status_code != 401:
                failures.append((method, path, r.status_code))
        self.assertEqual(failures, [], f"Endpoints not returning 401 unauthenticated: {failures}")

    async def test_invalid_and_expired_jwt_rejected(self):
        app.dependency_overrides.pop(get_current_user, None)
        bad_sig = jwt.encode(
            {"sub": DUMMY_UUID, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
            "wrong-secret-key-for-testing-12345",
            algorithm=settings.JWT_ALGORITHM,
        )
        expired = jwt.encode(
            {"sub": DUMMY_UUID, "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
            settings.JWT_SECRET_KEY or "fallback-secret",
            algorithm=settings.JWT_ALGORITHM,
        )
        for label, tok in (("invalid_sig", bad_sig), ("expired", expired), ("malformed", "not.a.jwt")):
            r = await self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
            self.assertEqual(r.status_code, 401, f"{label} expected 401, got {r.status_code}")

    async def test_disallowed_roles_receive_403_on_all_applicable_endpoints(self):
        all_roles = ("super_admin", "admin", "trainer", "learner")
        failures = []
        for method, path, _bad, allowed in PROTECTED_ENDPOINTS:
            for role in all_roles:
                if role in allowed:
                    continue
                self._set_role(role)
                r = await self.client.request(method, path)
                if r.status_code != 403:
                    failures.append((role, method, path, r.status_code, r.text[:120]))
        self.assertEqual(failures, [], f"RBAC 403 violations: {failures}")

    async def test_invalid_uuids_return_422(self):
        failures = []
        for method, _path, bad_path, allowed in PROTECTED_ENDPOINTS:
            if not bad_path:
                continue
            role = sorted(allowed)[0]
            self._set_role(role)
            r = await self.client.request(method, bad_path)
            if r.status_code != 422:
                failures.append((method, bad_path, r.status_code))
        self.assertEqual(failures, [], f"Invalid UUID routes not returning 422: {failures}")


if __name__ == "__main__":
    unittest.main()
