# RBAC & Swagger/OpenAPI Audit Report

## 1. Why There Is No Separate "RBAC" Tag Section in Swagger
RBAC (Role-Based Access Control) is **cross-cutting security**, not a separate CRUD resource. Per the Backend Team Guide PDF:
- The only role-management endpoint in the PDF is `PATCH /api/v1/users/{user_id}/role` (owned by **B1's organisation/users module** alongside `GET /users`, `DELETE /users/{user_id}`, and `/invitations`).
- Because organisation and user management are explicitly **out of scope**, no fake RBAC CRUD endpoints were created just to make a Swagger section appear.
- Instead, RBAC appears in Swagger via the **Authorize** button (`BearerAuth` JWT scheme) and padlock icons on all **65 protected endpoints** (only `GET /` and `GET /health` are public).

---

## 2. What Was Fixed in This Review
1. **Added OpenAPI `BearerAuth` security scheme (`app/core/auth.py`):**
   - Previously, `get_current_user` used a plain `Header(default=None)`, so FastAPI did **not** emit `components.securitySchemes` and Swagger UI had **no Authorize button**.
   - Replaced with `HTTPBearer(auto_error=False, scheme_name="BearerAuth", bearerFormat="JWT")`. Runtime behavior is unchanged (`401` JSON error shape on missing/invalid/expired tokens), and Swagger UI now shows **Authorize** + lock icons on all 65 protected endpoints.
2. **Unified all 10 API routers to import directly from `app/core/rbac.py`:**
   - Confirmed `from app.core.rbac import ...` in: `analytics.py`, `assignments.py`, `attempts.py`, `course_documents.py`, `courses.py`, `documents.py`, `evaluation.py`, `jobs.py`, `quizzes.py`, `tutor.py`.
   - Replaced generic `require_roles(...)` calls with named reusable dependencies: `require_admin`, `require_staff`, `require_learner`, `require_any_role`.
3. **Updated Swagger UI top description (`app/main.py`):** documents how Bearer JWT + RBAC apply across all 65 protected operations.

---

## 3. OpenAPI Security Verification Summary
- **Security scheme:** `components.securitySchemes.BearerAuth` (`type: "http"`, `scheme: "bearer"`, `bearerFormat: "JWT"`)
- **Total OpenAPI operations:** **67**
- **Protected (`security: [{"BearerAuth": []}]`):** **65**
- **Public (no security requirement):** **2** (`GET /`, `GET /health`)
- **Missing/misconfigured security entries:** **0**

---

## 4. Complete Endpoint-to-Role & Resource-Restriction Map (67 Operations)

| Method | Path | Security | Dependency | Allowed Roles | Resource-Level Restrictions |
|---|---|---|---|---|---|
| `GET` | `/` | Public | None | All | None |
| `GET` | `/health` | Public | None | All | Read-only `SELECT 1` DB check |
| `GET` | `/api/v1/courses` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | Admin/SA: all; Trainer: owned or enrolled; Learner: enrolled only |
| `POST` | `/api/v1/courses` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Sets `created_by = current_user.id` |
| `GET` | `/api/v1/courses/{course_id}` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()` (`404` if out of scope) |
| `PATCH` | `/api/v1/courses/{course_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `DELETE` | `/api/v1/courses/{course_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `GET` | `/api/v1/courses/{course_id}/topics` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/topics` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `PATCH` | `/api/v1/topics/{topic_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(topic.course_id)` |
| `DELETE` | `/api/v1/topics/{topic_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(topic.course_id)` |
| `GET` | `/api/v1/courses/{course_id}/enrollments` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/enrollments` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `DELETE` | `/api/v1/courses/{course_id}/enrollments/{user_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/documents` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()`, 25 MB, PDF/DOCX/TXT/MD, UUID storage name |
| `GET` | `/api/v1/courses/{course_id}/documents` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `GET` | `/api/v1/documents/{document_id}/chunks` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(doc.course_id)` |
| `POST` | `/api/v1/courses/{course_id}/search` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/documents/upload` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Legacy route; `ensure_course_access(course_id)` |
| `GET` | `/api/v1/documents/` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Legacy route; filtered to trainer's accessible courses |
| `GET` | `/api/v1/documents/{document_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Legacy route; `ensure_course_access(doc.course_id)` |
| `GET` | `/api/v1/documents/{document_id}/status` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Legacy route; `ensure_course_access(doc.course_id)` |
| `POST` | `/api/v1/documents/{document_id}/retry` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Legacy route; `ensure_course_access(doc.course_id)` + `status=='failed'` |
| `DELETE` | `/api/v1/documents/{document_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | Legacy route; `ensure_course_access(doc.course_id)` |
| `GET` | `/api/v1/jobs/{job_id}` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | Admin/SA: any; others: `job.created_by == current_user.id` (`404` else) |
| `POST` | `/api/v1/courses/{course_id}/quizzes` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/quizzes/generate` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()`, queues `quiz_generation` job |
| `GET` | `/api/v1/courses/{course_id}/quizzes` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()`; learners see `published` only |
| `GET` | `/api/v1/quizzes/{quiz_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` (answer keys hidden from learners) |
| `PUT` | `/api/v1/quizzes/{quiz_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` + drafts only |
| `DELETE` | `/api/v1/quizzes/{quiz_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `POST` | `/api/v1/quizzes/{quiz_id}/questions` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `PUT` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `DELETE` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `POST` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}/regenerate` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `POST` | `/api/v1/quizzes/{quiz_id}/publish` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` + question validation |
| `POST` | `/api/v1/quizzes/{quiz_id}/unpublish` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `GET` | `/api/v1/quizzes/{quiz_id}/export` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `POST` | `/api/v1/quizzes/{quiz_id}/attempts` | `BearerAuth` | `require_learner` | `learner` | Enrolled + published + no duplicate (`409`); answers hidden |
| `PUT` | `/api/v1/attempts/{attempt_id}/answers` | `BearerAuth` | `require_learner` | `learner` | Owner only (`404`) + `in_progress` + not expired |
| `POST` | `/api/v1/attempts/{attempt_id}/submit` | `BearerAuth` | `require_learner` | `learner` | Owner only (`404`) + no double submit (`409`) |
| `GET` | `/api/v1/attempts/{attempt_id}` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | Learner: own only (answers hidden if `in_progress`); Trainer: own course |
| `GET` | `/api/v1/quizzes/{quiz_id}/attempts` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `GET` | `/api/v1/me/attempts` | `BearerAuth` | `require_learner` | `learner` | `attempt.user_id == current_user.id` |
| `POST` | `/api/v1/courses/{course_id}/assignments` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/assignments/generate` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `GET` | `/api/v1/courses/{course_id}/assignments` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()`; learners see `published` only |
| `GET` | `/api/v1/assignments/{assignment_id}` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()`; learners: `published` only & `model_answer=None` |
| `PUT` | `/api/v1/assignments/{assignment_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` + drafts only |
| `POST` | `/api/v1/assignments/{assignment_id}/publish` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/assignments/{assignment_id}/submissions` | `BearerAuth` | `require_learner` | `learner` | Enrolled + published + no duplicate (`409`) |
| `GET` | `/api/v1/assignments/{assignment_id}/submissions` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(assignment.course_id)` |
| `PATCH` | `/api/v1/submissions/{submission_id}/grade` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(assignment.course_id)` |
| `POST` | `/api/v1/courses/{course_id}/tutor/conversations` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()` |
| `GET` | `/api/v1/courses/{course_id}/tutor/conversations` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | `ensure_course_access()` + own conversations only |
| `GET` | `/api/v1/tutor/conversations/{conversation_id}` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | Owner only (`404` else) |
| `POST` | `/api/v1/tutor/conversations/{conversation_id}/messages` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | Owner only (`404` else), SSE stream |
| `DELETE` | `/api/v1/tutor/conversations/{conversation_id}` | `BearerAuth` | `require_any_role` | `super_admin`, `admin`, `trainer`, `learner` | Owner only (`404` else) |
| `GET` | `/api/v1/analytics/quizzes/{quiz_id}` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access(quiz.course_id)` |
| `GET` | `/api/v1/analytics/courses/{course_id}/weak-topics` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `GET` | `/api/v1/me/progress` | `BearerAuth` | `require_learner` | `learner` | `current_user.id` only |
| `GET` | `/api/v1/analytics/usage` | `BearerAuth` | `require_admin` | `super_admin`, `admin` | Platform-wide usage & cost |
| `GET` | `/api/v1/courses/{course_id}/eval-cases` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/eval-cases` | `BearerAuth` | `require_staff` | `super_admin`, `admin`, `trainer` | `ensure_course_access()` |
| `POST` | `/api/v1/courses/{course_id}/evaluations` | `BearerAuth` | `require_admin` | `super_admin`, `admin` | Admin / Super Admin only |
| `GET` | `/api/v1/evaluations` | `BearerAuth` | `require_admin` | `super_admin`, `admin` | Admin / Super Admin only |
| `GET` | `/api/v1/evaluations/{run_id}` | `BearerAuth` | `require_admin` | `super_admin`, `admin` | Admin / Super Admin only |

*(Count: 2 public + 65 protected = **67 operations**.)*

---

## 5. How to Test Each Role Directly in Swagger UI (`/docs`)
1. Make sure `JWT_SECRET_KEY` is set in your `.env` (for example a temporary local secret like `JWT_SECRET_KEY=local-dev-secret-change-me`).
2. Start the server:
   ```bash
   uvicorn app.main:app --reload
   ```
3. Generate a short-lived local JWT for any seeded user ID (read-only, no DB writes):
   ```bash
   venv/bin/python -c '
   import jwt, datetime
   from app.core.config import settings
   roles = {
     "super_admin": "41b7acf4-d337-402d-be95-c0aea8646d02",
     "admin":       "878ac222-1ca3-473a-a9af-ecec84c1b64f",
     "trainer1":    "31826e5a-6a3b-4e85-8cf8-79484da4a6cd",
     "trainer2":    "8f1198ae-8f61-44e7-bf47-711e9d822637",
     "learner1":    "3d86095f-add3-4563-9ac2-4ec2a983e192",
   }
   for name, uid in roles.items():
     tok = jwt.encode({"user_id": uid, "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
     print(name, ":", tok)
   '
   ```
4. Open `http://localhost:8000/docs` in your browser.
5. Click the green **Authorize** button at the top right, paste **only the token string** (without `Bearer `), and click **Authorize** → **Close**.
6. Call any **read-only `GET`** endpoint (avoid `POST`/`PUT`/`PATCH`/`DELETE` if you want Supabase untouched):
   - **`super_admin` / `admin`:** `GET /api/v1/courses` (`total=3`), `GET /api/v1/analytics/usage` (`200`), `GET /api/v1/evaluations` (`200`).
   - **`trainer1`:** `GET /api/v1/courses` (`total=1`, Course 1 only), `GET /api/v1/analytics/usage` (`403`), `GET /api/v1/courses/{course2_id}` (`404`).
   - **`trainer2`:** `GET /api/v1/courses` (`total=1`, Course 2 only), `GET /api/v1/courses/{course1_id}` (`404`).
   - **`learner1`:** `GET /api/v1/courses` (enrolled courses only), `GET /api/v1/quizzes/{quiz_id}` (`403`), `GET /api/v1/assignments/{assignment_id}` (`model_answer: null`), `GET /api/v1/me/attempts` (`200`).
   - To switch roles, click **Authorize** → **Logout**, paste the next role's token, and click **Authorize**.
