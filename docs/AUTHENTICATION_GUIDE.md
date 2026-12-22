# Authentication & RBAC Guide

## 1. Scheme & Token Format
- **Scheme:** Bearer JWT (`Authorization: Bearer <access_token>`)
- **Algorithm:** `JWT_ALGORITHM` from `.env` (default `HS256`)
- **Expiry:** `ACCESS_TOKEN_EXPIRE_MINUTES` from `.env` (default `30` minutes)
- **Password Hashing:** Argon2id (`argon2-cffi`)
- **JWT Claims:** `sub`, `user_id`, `role`, `iat`, `exp`
- **Refresh Tokens / Logout:** **Not implemented** yet (`POST /api/v1/auth/refresh` and `POST /api/v1/auth/logout` do not exist). Frontend should redirect to login on `401 unauthorized`.

---

## 2. Implemented Auth Endpoints

| Method | Endpoint | Auth | Notes |
|---|---|---|---|
| `POST` | `/api/v1/auth/signup` | Public | Always assigns `role: "learner"`. Returns `201`. Duplicate email → `409`. |
| `POST` | `/api/v1/auth/login` | Public | Wrong email/password → generic `401`. Inactive account → `403`. Returns `200`. |
| `PATCH` | `/api/v1/users/{user_id}/role` | `BearerAuth` (`super_admin`/`admin`) | `admin` cannot assign/edit `super_admin` (`403`). Demoting last admin → `409`. |

### Signup Example
Request:
```json
{ "full_name": "Jane Doe", "email": "jane@example.com", "password": "strong-password" }
```
Response (`201 Created`):
```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user": { "id": "<uuid>", "full_name": "Jane Doe", "email": "jane@example.com", "role": "learner" }
}
```

### Login Example
Request:
```json
{ "email": "jane@example.com", "password": "strong-password" }
```
Response (`200 OK`): same `AuthResponse` shape as signup (`password_hash` is never returned).

---

## 3. Roles & Permissions (`app/core/rbac.py`)

| Role | Access |
|---|---|
| `super_admin` | Full access including `/api/v1/organizations` and assigning/changing `super_admin`. |
| `admin` | Full access to courses, docs, quizzes, assignments, usage analytics, evaluations, and promoting to `trainer`/`admin`. **Cannot** manage organizations or `super_admin`. |
| `trainer` | Scoped to courses they own (`courses.created_by == user.id`) or are enrolled in. Cross-course access returns `404`. |
| `learner` | Enrolled courses, published quizzes/assignments (no answer keys or `model_answer`), own attempts/submissions/conversations/progress. |

- **Public (4):** `GET /`, `GET /health`, `POST /api/v1/auth/signup`, `POST /api/v1/auth/login`.
- **Protected (71):** All other operations require `Authorization: Bearer <access_token>`.

---

## 4. Test Accounts
Seeded accounts exist in Supabase for `super_admin`, `admin`, `trainer`, and `learner` roles (see your team's internal seed script for exact dev emails; **passwords and hashes are intentionally omitted from this document**).
- To create a fresh learner account safely for frontend dev: call `POST /api/v1/auth/signup`.
- To promote that test user to `trainer` or `admin`: have an admin call `PATCH /api/v1/users/{user_id}/role`.
