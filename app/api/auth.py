"""Authentication: HTTP layer only (no database access, no business rules).

Owner: B1
Responsibility: Sign-up, login, token refresh, logout, accept invite, current user
Endpoints (Backend Team Guide, API specification):
  POST /auth/signup (Public)
  POST /auth/login (Public)
  POST /auth/refresh (Public)
  POST /auth/logout (A,T,L)
  GET /auth/me (A,T,L)
  POST /auth/accept-invite (Public)
"""

from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])
