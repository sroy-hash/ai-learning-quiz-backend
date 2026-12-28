import os
import unittest

import httpx
from sqlalchemy import text

from app.core.security import create_access_token
from app.db.session import engine
from app.main import fastapi_app as app


RUN_LIVE = os.getenv("RUN_LIVE_TESTS", "1") == "1"


@unittest.skipUnless(RUN_LIVE, "Live read-only Supabase tests disabled (RUN_LIVE_TESTS=0)")
class TestLiveReadOnlySupabase(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        await engine.dispose()

    async def test_users_organisation_fk_and_nisum_backfill(self):
        async with engine.connect() as conn:
            await conn.execute(text("SET TRANSACTION READ ONLY"))
            col = (await conn.execute(text("""
                SELECT data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema='public' AND table_name='users' AND column_name='organisation'
            """))).mappings().one()
            self.assertEqual(col["data_type"], "uuid")
            self.assertEqual(col["is_nullable"], "NO")

            unlinked = (await conn.execute(text("SELECT COUNT(*) FROM users WHERE organisation IS NULL"))).scalar_one()
            self.assertEqual(unlinked, 0)

            nisum_count = (await conn.execute(text("SELECT COUNT(*) FROM organizations WHERE lower(name)='nisum'"))).scalar_one()
            self.assertEqual(nisum_count, 1)

    async def test_live_readonly_get_endpoints_across_modules(self):
        async with engine.connect() as conn:
            await conn.execute(text("SET TRANSACTION READ ONLY"))
            sa = (await conn.execute(text("SELECT id, role, organisation FROM users WHERE role='super_admin' AND is_active=true LIMIT 1"))).mappings().one()
            lr = (await conn.execute(text("SELECT id, role, organisation FROM users WHERE role='learner' AND is_active=true LIMIT 1"))).mappings().one()
            course_id = (await conn.execute(text("SELECT id FROM courses LIMIT 1"))).scalar_one()
            quiz_id = (await conn.execute(text("SELECT id FROM quizzes LIMIT 1"))).scalar_one()
            doc_id = (await conn.execute(text("SELECT id FROM documents LIMIT 1"))).scalar_one()
            job_id = (await conn.execute(text("SELECT id FROM ai_jobs LIMIT 1"))).scalar_one()
            asgn_id = (await conn.execute(text("SELECT id FROM assignments LIMIT 1"))).scalar_one()
            eval_id = (await conn.execute(text("SELECT id FROM evaluation_runs LIMIT 1"))).scalar_one()

        sa_h = {"Authorization": f"Bearer {create_access_token(sa['id'], sa['role'], sa['organisation'])}"}
        lr_h = {"Authorization": f"Bearer {create_access_token(lr['id'], lr['role'], lr['organisation'])}"}

        checks = [
            ("/health", None),
            ("/api/v1/auth/me", sa_h),
            ("/api/v1/users", sa_h),
            ("/api/v1/invitations", sa_h),
            ("/api/v1/organizations", sa_h),
            ("/api/v1/courses", sa_h),
            (f"/api/v1/courses/{course_id}", sa_h),
            (f"/api/v1/courses/{course_id}/topics", sa_h),
            (f"/api/v1/courses/{course_id}/enrollments", sa_h),
            (f"/api/v1/courses/{course_id}/documents", sa_h),
            (f"/api/v1/documents/{doc_id}", sa_h),
            (f"/api/v1/documents/{doc_id}/status", sa_h),
            (f"/api/v1/documents/{doc_id}/chunks", sa_h),
            (f"/api/v1/courses/{course_id}/quizzes", sa_h),
            (f"/api/v1/quizzes/{quiz_id}", sa_h),
            (f"/api/v1/quizzes/{quiz_id}/attempts", sa_h),
            (f"/api/v1/courses/{course_id}/assignments", sa_h),
            (f"/api/v1/assignments/{asgn_id}", sa_h),
            (f"/api/v1/courses/{course_id}/tutor/conversations", sa_h),
            (f"/api/v1/jobs/{job_id}", sa_h),
            (f"/api/v1/analytics/quizzes/{quiz_id}", sa_h),
            (f"/api/v1/analytics/courses/{course_id}/weak-topics", sa_h),
            ("/api/v1/analytics/usage", sa_h),
            (f"/api/v1/courses/{course_id}/eval-cases", sa_h),
            ("/api/v1/evaluations", sa_h),
            (f"/api/v1/evaluations/{eval_id}", sa_h),
            ("/api/v1/me/attempts", lr_h),
            ("/api/v1/me/progress", lr_h),
        ]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            for path, hdr in checks:
                r = await client.get(path, headers=hdr)
                self.assertEqual(r.status_code, 200, f"{path} returned {r.status_code}: {r.text[:160]}")


if __name__ == "__main__":
    unittest.main()
