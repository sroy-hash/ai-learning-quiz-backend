"""Evaluation: HTTP layer only (no database access, no business rules).

Owner: B3
Responsibility: Evaluation case endpoints, trigger a run, list runs
Endpoints (Backend Team Guide, API specification):
  GET /courses/{course_id}/eval-cases (A,T)
  POST /courses/{course_id}/eval-cases (A,T)
  POST /courses/{course_id}/evaluations (A)
  GET /evaluations (A)
"""

from fastapi import APIRouter

router = APIRouter(prefix="", tags=["evaluation"])
