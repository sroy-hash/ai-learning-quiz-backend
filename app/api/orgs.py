"""Organisations, users and invitations: HTTP layer only (no database access, no business rules).

Owner: B1
Responsibility: Organisation settings, users, roles, invitations
Endpoints (Backend Team Guide, API specification):
  GET /org (A,T,L)
  PATCH /org (A)
  GET /users (A,T)
  PATCH /users/{user_id}/role (A)
  DELETE /users/{user_id} (A)
  POST /invitations (A)
  GET /invitations (A)
  DELETE /invitations/{id} (A)
"""

from fastapi import APIRouter

router = APIRouter(prefix="", tags=["orgs"])
