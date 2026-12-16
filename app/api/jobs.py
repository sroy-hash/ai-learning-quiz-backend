"""Job queue and worker: HTTP layer only (no database access, no business rules).

Owner: B3
Responsibility: ai_jobs table access, queue claim (FOR UPDATE SKIP LOCKED), worker loop, job status endpoint
Endpoints (Backend Team Guide, API specification):
  GET /jobs/{job_id} (A,T,L; creator or Admin only)
"""

from fastapi import APIRouter

router = APIRouter(prefix="/jobs", tags=["jobs"])
