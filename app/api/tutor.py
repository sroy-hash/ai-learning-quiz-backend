"""Tutor conversations: HTTP layer only (no database access, no business rules).

Owner: B3
Responsibility: Conversations, messages, the Server-Sent Events streaming endpoint
Endpoints (Backend Team Guide, API specification):
  POST /courses/{course_id}/tutor/conversations (L,T)
  GET /courses/{course_id}/tutor/conversations (L,T)
  GET /tutor/conversations/{conversation_id} (L,T)
  POST /tutor/conversations/{conversation_id}/messages (L,T) [SSE: token, citations, done]
  DELETE /tutor/conversations/{conversation_id} (L,T)
"""

from fastapi import APIRouter

router = APIRouter(prefix="", tags=["tutor"])
