"""Analytics and usage: HTTP layer only (no database access, no business rules).

Owner: B3
Responsibility: Quiz results, weak topics, learner progress, usage and cost
Endpoints (Backend Team Guide, API specification):
  GET /analytics/quizzes/{quiz_id} (A,T)
  GET /analytics/courses/{course_id}/weak-topics (A,T)
  GET /me/progress (L)
  GET /analytics/usage (A)
"""

from fastapi import APIRouter

router = APIRouter(prefix="", tags=["analytics"])
