"""Assignments and submissions: HTTP layer only (no database access, no business rules).

Owner: B3
Responsibility: Assignment CRUD, generation request, submissions, trainer grading
Endpoints (Backend Team Guide, API specification):
  POST /courses/{course_id}/assignments/generate (A,T)
  GET /courses/{course_id}/assignments (A,T,L)
  GET /assignments/{assignment_id} (A,T,L)
  PUT /assignments/{assignment_id} (A,T)
  POST /assignments/{assignment_id}/publish (A,T)
  POST /assignments/{assignment_id}/submissions (L)
  GET /assignments/{assignment_id}/submissions (A,T)
  PATCH /submissions/{submission_id}/grade (A,T)
"""

from fastapi import APIRouter

router = APIRouter(prefix="", tags=["assignments"])
