import io
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from app.api import documents as documents_api
from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.document import Document
from app.models.job import AIJob
from app.models.reference import DocumentChunk
from app.services import course_document_service


class _ScalarResult:
    def __init__(self, rows):
        self._rows = rows

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None

    def scalar_one(self):
        return self._rows[0]

    def scalars(self):
        class _S:
            def __init__(self, r): self._r = r
            def all(self): return list(self._r)
        return _S(self._rows)

    def all(self):
        return list(self._rows)


class _DocMemDB:
    def __init__(self, docs: list[Document]):
        self.docs = docs
        self.lookup_mode = "by_id"
        self.last_target = None

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, Document):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.docs.append(obj)

    async def delete(self, obj):
        if obj in self.docs:
            self.docs.remove(obj)

    async def execute(self, stmt):
        sql = " ".join(str(stmt).lower().split())
        where_clause = sql.split(" where ", 1)[1] if " where " in sql else ""
        params = stmt.compile().params
        vals = list(params.values())
        if "count(" in sql:
            return _ScalarResult([len(self.docs)])
        if "content_hash" in where_clause:
            cid = next((v for v in vals if isinstance(v, uuid.UUID)), None)
            h = next((v for v in vals if isinstance(v, str) and len(v) == 64), None)
            matches = [d.id for d in self.docs if (cid is None or d.course_id == cid) and d.content_hash == h]
            return _ScalarResult(matches)
        if "documents.id =" in where_clause:
            did = next((v for v in vals if isinstance(v, uuid.UUID)), None)
            matches = [d for d in self.docs if d.id == did]
            return _ScalarResult(matches)
        return _ScalarResult(list(self.docs))

    async def flush(self): pass
    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now


class TestDocumentsHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_id = uuid.uuid4()
        self.course_id = uuid.uuid4()
        self.trainer = CurrentUser(id=uuid.uuid4(), email="tr@t.io", full_name="Trainer", role="trainer", organisation=self.org_id)
        self.learner = CurrentUser(id=uuid.uuid4(), email="lr@t.io", full_name="Learner", role="learner", organisation=self.org_id)

        self.docs: list[Document] = []
        self.jobs: list[AIJob] = []
        self.uploaded_paths: list[str] = []
        self.deleted_paths: list[str] = []
        self.chunks: list[DocumentChunk] = []
        self.db = _DocMemDB(self.docs)

        async def ensure_access(_db, cid, _u, message="Course not found."):
            if cid != self.course_id:
                from app.core.errors import not_found
                raise not_found(message)

        async def topic_ok(_db, _tid, cid):
            return cid == self.course_id

        async def c_exists(_db, cid):
            return cid == self.course_id

        async def fake_enqueue(db, job_type, payload, course_id=None, created_by=None, max_attempts=3, commit=True):
            now = datetime.now(timezone.utc)
            job = AIJob(id=uuid.uuid4(), type=job_type, status="queued", payload=payload, course_id=course_id,
                        created_by=created_by, attempts=0, max_attempts=max_attempts, run_after=now,
                        created_at=now, updated_at=now)
            self.jobs.append(job)
            return job

        def fake_upload(storage_path, content, mime_type):
            self.uploaded_paths.append(storage_path)

        def fake_delete(storage_path):
            self.deleted_paths.append(storage_path)

        async def list_course_docs(_db, cid, status_filter, page, page_size):
            rows = [d for d in self.docs if d.course_id == cid and (not status_filter or d.status == status_filter)]
            return rows, len(rows)

        async def get_doc(_db, did):
            return next((d for d in self.docs if d.id == did), None)

        async def list_doc_chunks(_db, did, page, page_size):
            rows = [c for c in self.chunks if c.document_id == did]
            return rows, len(rows)

        async def list_course_chunks(_db, cid):
            return [c for c in self.chunks if c.course_id == cid]

        async def accessible_courses(_db, _u):
            return {self.course_id}

        self._patches = [
            patch.object(documents_api, "ensure_course_access", ensure_access),
            patch.object(documents_api, "get_accessible_course_ids_for_user", accessible_courses),
            patch.object(documents_api, "enqueue_job", fake_enqueue),
            patch.object(documents_api, "upload_file_to_storage", fake_upload),
            patch.object(documents_api, "delete_file_from_storage", fake_delete),
            patch.object(course_document_service, "ensure_course_access", ensure_access),
            patch.object(course_document_service, "topic_belongs_to_course", topic_ok),
            patch.object(course_document_service, "course_exists", c_exists),
            patch.object(course_document_service, "enqueue_job", fake_enqueue),
            patch.object(course_document_service, "upload_file_to_storage", fake_upload),
            patch.object(course_document_service, "delete_file_from_storage", fake_delete),
            patch.object(course_document_service, "list_documents_for_course", list_course_docs),
            patch.object(course_document_service, "get_document_by_id", get_doc),
            patch.object(course_document_service, "list_chunks_for_document", list_doc_chunks),
            patch.object(course_document_service, "list_chunks_for_course", list_course_chunks),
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

    async def test_course_document_upload_chunks_search_retry_and_delete(self):
        # Unsupported file type -> 415
        bad_ext = await self.client.post(
            f"/api/v1/courses/{self.course_id}/documents",
            files={"file": ("malware.exe", b"binary", "application/octet-stream")},
        )
        self.assertEqual(bad_ext.status_code, 415)

        # Empty file -> 400
        empty = await self.client.post(
            f"/api/v1/courses/{self.course_id}/documents",
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        self.assertEqual(empty.status_code, 400)

        # Valid course document upload -> 202 with job_id
        up = await self.client.post(
            f"/api/v1/courses/{self.course_id}/documents",
            files={"file": ("notes.txt", b"FastAPI uses Pydantic for validation.", "text/plain")},
        )
        self.assertEqual(up.status_code, 202)
        did = uuid.UUID(up.json()["document"]["id"])
        self.assertIsNotNone(up.json()["job_id"])
        self.assertEqual(len(self.uploaded_paths), 1)

        # Duplicate upload in same course -> 409
        dup = await self.client.post(
            f"/api/v1/courses/{self.course_id}/documents",
            files={"file": ("notes2.txt", b"FastAPI uses Pydantic for validation.", "text/plain")},
        )
        self.assertEqual(dup.status_code, 409)

        # List course docs & global docs & single doc & status
        self.assertEqual((await self.client.get(f"/api/v1/courses/{self.course_id}/documents")).json()["total"], 1)
        self.assertEqual((await self.client.get("/api/v1/documents/")).status_code, 200)
        self.assertEqual((await self.client.get(f"/api/v1/documents/{did}")).status_code, 200)
        self.assertEqual((await self.client.get(f"/api/v1/documents/{did}/status")).status_code, 200)

        # Seed a chunk for chunks & search endpoints
        self.chunks.append(DocumentChunk(
            id=uuid.uuid4(), document_id=did, course_id=self.course_id,
            chunk_index=0, page_number=1, heading="Intro",
            content="FastAPI uses Pydantic for request validation.",
            token_count=6, created_at=datetime.now(timezone.utc),
        ))
        ch = await self.client.get(f"/api/v1/documents/{did}/chunks")
        self.assertEqual(ch.status_code, 200)
        self.assertEqual(ch.json()["total"], 1)

        sr = await self.client.post(f"/api/v1/courses/{self.course_id}/search", json={"query": "Pydantic validation", "top_k": 5})
        self.assertEqual(sr.status_code, 200)
        self.assertGreaterEqual(len(sr.json()), 1)

        # Retry on non-failed doc -> 409
        self.assertEqual((await self.client.post(f"/api/v1/documents/{did}/retry")).status_code, 409)

        # Retry on failed doc -> 200 & queues new ingest job
        self.docs[0].status = "failed"
        rt = await self.client.post(f"/api/v1/documents/{did}/retry")
        self.assertEqual(rt.status_code, 200)
        self.assertEqual(rt.json()["status"], "uploaded")
        self.assertIsNotNone(rt.json()["job_id"])

        # Legacy POST /documents/upload works too (201)
        leg = await self.client.post(
            "/api/v1/documents/upload",
            data={"course_id": str(self.course_id)},
            files={"file": ("legacy.md", b"# Legacy upload content", "text/markdown")},
        )
        self.assertEqual(leg.status_code, 201)

        # Learner blocked from document endpoints
        self._set_user(self.learner)
        self.assertEqual((await self.client.get(f"/api/v1/documents/{did}")).status_code, 403)
        self.assertEqual((await self.client.delete(f"/api/v1/documents/{did}")).status_code, 403)

        # Delete document removes from DB & storage
        self._set_user(self.trainer)
        self.assertEqual((await self.client.delete(f"/api/v1/documents/{did}")).status_code, 204)
        self.assertEqual(len(self.deleted_paths), 1)
        self.assertEqual((await self.client.delete(f"/api/v1/documents/{did}")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
