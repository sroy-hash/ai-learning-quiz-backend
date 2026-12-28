import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.tutor import TutorConversation, TutorMessage, TutorMessageCitation
from app.services import tutor_service


class _TutorMemDB:
    def __init__(self, convs, msgs, cits):
        self.convs = convs
        self.msgs = msgs
        self.cits = cits

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if isinstance(obj, TutorConversation):
            obj.created_at = getattr(obj, "created_at", None) or now
            obj.updated_at = getattr(obj, "updated_at", None) or now
            self.convs.append(obj)
        elif isinstance(obj, TutorMessage):
            obj.created_at = getattr(obj, "created_at", None) or now
            self.msgs.append(obj)
        elif isinstance(obj, TutorMessageCitation):
            self.cits.append(obj)

    async def delete(self, obj):
        if obj in self.convs:
            self.convs.remove(obj)

    async def flush(self): pass
    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, _obj): pass


class TestTutorConversationsAndSSE(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_id = uuid.uuid4()
        self.course_id = uuid.uuid4()
        self.learner = CurrentUser(id=uuid.uuid4(), email="lr@t.io", full_name="Learner", role="learner", organisation=self.org_id)
        self.other = CurrentUser(id=uuid.uuid4(), email="lr2@t.io", full_name="Other", role="learner", organisation=self.org_id)

        self.convs: list[TutorConversation] = []
        self.msgs: list[TutorMessage] = []
        self.cits: list[TutorMessageCitation] = []
        self.db = _TutorMemDB(self.convs, self.msgs, self.cits)

        async def ensure_access(_db, cid, _u, message="Course not found."):
            if cid != self.course_id:
                from app.core.errors import not_found
                raise not_found(message)

        async def list_convs(db, course_id, user_id, page, page_size):
            rows = [c for c in self.convs if c.course_id == course_id and c.user_id == user_id]
            return rows, len(rows)

        async def get_conv(_db, conv_id):
            return next((c for c in self.convs if c.id == conv_id), None)

        async def list_msgs(_db, conv_id):
            return [m for m in self.msgs if m.conversation_id == conv_id]

        async def list_cits(_db, msg_ids):
            s = set(msg_ids)
            return [c for c in self.cits if c.message_id in s]

        async def list_chunks(_db, _cid):
            return []

        async def record_usage(**_kwargs):
            return None

        self._patches = [
            patch.object(tutor_service, "ensure_course_access", ensure_access),
            patch.object(tutor_service, "list_user_conversations", list_convs),
            patch.object(tutor_service, "get_conversation_by_id", get_conv),
            patch.object(tutor_service, "list_messages_for_conversation", list_msgs),
            patch.object(tutor_service, "list_citations_for_messages", list_cits),
            patch.object(tutor_service, "list_course_chunks_for_tutor", list_chunks),
            patch.object(tutor_service, "record_usage_event", record_usage),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)

        async def fake_db():
            yield self.db

        app.dependency_overrides[get_db] = fake_db
        self._set_user(self.learner)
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

    async def test_tutor_conversation_ownership_sse_stream_and_delete(self):
        # Create conversation
        cr = await self.client.post(f"/api/v1/courses/{self.course_id}/tutor/conversations", json={"title": "Help me"})
        self.assertEqual(cr.status_code, 201)
        conv_id = cr.json()["id"]

        # List own conversations
        lst = await self.client.get(f"/api/v1/courses/{self.course_id}/tutor/conversations")
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(lst.json()["total"], 1)

        # Send message -> SSE stream with token, citations, done events
        msg_resp = await self.client.post(
            f"/api/v1/tutor/conversations/{conv_id}/messages",
            json={"content": "Explain Python decorators"},
        )
        self.assertEqual(msg_resp.status_code, 200)
        self.assertIn("text/event-stream", msg_resp.headers.get("content-type", ""))
        body = msg_resp.text
        self.assertIn("event: token", body)
        self.assertIn("event: citations", body)
        self.assertIn("event: done", body)

        # Get conversation detail with saved messages
        det = await self.client.get(f"/api/v1/tutor/conversations/{conv_id}")
        self.assertEqual(det.status_code, 200)
        self.assertEqual(len(det.json()["messages"]), 2)

        # Other user cannot read, message, or delete conversation (404)
        self._set_user(self.other)
        self.assertEqual((await self.client.get(f"/api/v1/tutor/conversations/{conv_id}")).status_code, 404)
        self.assertEqual((await self.client.post(f"/api/v1/tutor/conversations/{conv_id}/messages", json={"content": "hi"})).status_code, 404)
        self.assertEqual((await self.client.delete(f"/api/v1/tutor/conversations/{conv_id}")).status_code, 404)

        # Owner deletes conversation
        self._set_user(self.learner)
        self.assertEqual((await self.client.delete(f"/api/v1/tutor/conversations/{conv_id}")).status_code, 204)
        self.assertEqual((await self.client.get(f"/api/v1/tutor/conversations/{conv_id}")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
