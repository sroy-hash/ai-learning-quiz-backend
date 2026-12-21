# RBAC Implementation Report

## 1. Existing Role System Reused
No new role system was introduced. RBAC strictly reuses the live `public.users.role` values:
- `super_admin` — inherits all `admin` and `trainer` privileges (full platform access).
- `admin` — inherits all `trainer` privileges (full access across all courses, jobs, usage analytics, and evaluations).
- `trainer` — permitted on trainer operations **strictly within courses they own (`courses.created_by == user.id`) or are enrolled in**. Cross-course access returns `404 not_found` to prevent ID probing.
- `learner` — permitted on enrolled courses, published quizzes/assignments, their own attempts/submissions/conversations, and `/me/*` endpoints.

*(Organisation scoping: verified 0 organisation tables and 0 `org_id` columns exist in the live Supabase database; organisation management was not implemented per scope.)*

---

## 2. Centralized RBAC Module (`app/core/rbac.py`)
Created one centralized authorization module used across routers and services:
- **Role dependencies:** `require_authenticated`, `require_admin` (`super_admin`, `admin`), `require_staff` (`super_admin`, `admin`, `trainer`), `require_learner` (`learner`), `require_any_role` (all 4 roles), and `require_roles(...)`.
- **Course-scope helpers:**
  - `can_access_course(db, course_id, current_user)`
  - `ensure_course_access(db, course_id, current_user, message=...)` (raises `404`)
  - `get_accessible_course_ids_for_user(db, current_user)` (`None` for admins; scoped set for trainers/learners)
  - `build_course_scope_condition(user)` (SQLAlchemy filter for `GET /courses`)

---

## 3. RBAC Gaps Discovered & Fixed
1. **Unauthenticated legacy document endpoints (`app/api/documents.py`)** — All 6 routes (`POST /upload`, `GET /`, `GET /{id}`, `GET /{id}/status`, `POST /{id}/retry`, `DELETE /{id}`) previously had zero auth/role checks. **Fixed:** Added `require_staff` + `ensure_course_access` / scoped listing.
2. **Missing trainer course scope across modules** — Previously any trainer could access/modify resources belonging to another trainer's course. **Fixed** across:
   - `app/services/course_service.py` + `app/api/courses.py` (`GET /courses` filtered to owned/enrolled for trainers; all course/topic/enrollment operations scoped).
   - `app/services/course_document_service.py` + `app/api/course_documents.py` (upload/list/chunks/search scoped).
   - `app/services/quiz_service.py` + `app/api/quizzes.py` (all 13 quiz/question/publish/export operations scoped).
   - `app/services/attempt_service.py` + `app/api/attempts.py` (`get_attempt_detail` and `get_quiz_attempt_summaries` scoped for trainers).
   - `app/services/assignment_service.py` + `app/api/assignments.py` (all assignment/submission/grade operations scoped).
   - `app/services/tutor_service.py` (`create_conversation` & `list_conversations` enforce course access for both trainers and learners).
   - `app/services/analytics_service.py` + `app/api/analytics.py` (`quiz analytics` & `weak-topics` scoped).
   - `app/services/evaluation_service.py` + `app/api/evaluation.py` (`eval-cases` list/create scoped).

---

## 4. Permission Matrix Summary (67 OpenAPI Operations)
| Module | Unauth | Learner | Trainer (Own Course) | Trainer (Other Course) | Admin / Super Admin |
|---|---|---|---|---|---|
| Public (`/`, `/health`) | `200` | `200` | `200` | `200` | `200` |
| `GET /courses` | `401` | Enrolled only | Owned/enrolled only | Excluded | All courses |
| `POST /courses` | `401` | `403` | `201` | `201` | `201` |
| Course detail / topics (`GET`) | `401` | Enrolled (`404` else) | `200` | `404` | `200` |
| Course/topic write & enrollments | `401` | `403` | Allowed | `404` | Allowed |
| Documents (legacy + course routes, chunks, search) | `401` | `403` | Allowed | `404` | Allowed |
| `GET /courses/{id}/quizzes` | `401` | Published only | All statuses | `404` | All statuses |
| Quiz detail/CRUD/questions/publish/export | `401` | `403` | Allowed | `404` | Allowed |
| Start/save/submit attempt, `/me/attempts`, `/me/progress` | `401` | Own + enrolled | `403` | `403` | `403` |
| `GET /attempts/{id}` | `401` | Own only (answers hidden while `in_progress`) | Own course | `404` | All |
| `GET /quizzes/{id}/attempts` | `401` | `403` | Own course | `404` | All |
| `GET /courses/{id}/assignments` & `/{id}` | `401` | Published, `model_answer=None` | All + `model_answer` | `404` | All + `model_answer` |
| Assignment write/submissions/grade | `401` | `403` | Own course | `404` | All |
| `POST /assignments/{id}/submissions` | `401` | Enrolled (`409` dup) | `403` | `403` | `403` |
| Tutor conversations & SSE messages | `401` | Own + enrolled | Own + own course | `404` | Own + all courses |
| `GET /jobs/{job_id}` | `401` | Creator only (`404` else) | Creator only (`404` else) | `404` | All |
| Quiz analytics & weak-topics | `401` | `403` | Own course | `404` | All |
| `GET/POST /courses/{id}/eval-cases` | `401` | `403` | Own course | `404` | All |
| Usage analytics & evaluation runs (`POST`/`GET`) | `401` | `403` | `403` | `403` | Allowed |

---

## 5. Verification Summary
- **Live read-only Supabase (`qa_readonly_live.py`):** **73 / 73 PASS** (`SET TRANSACTION READ ONLY` enforced on PostgreSQL).
- **Isolated mocked API + RBAC + unit (`qa_isolated_suite.py`):** **116 / 116 PASS** (zero Supabase writes).
- See [RBAC_TEST_MATRIX.md](RBAC_TEST_MATRIX.md), [API_QA_REPORT.md](API_QA_REPORT.md), [API_TEST_CASES.md](API_TEST_CASES.md), and [TEST_COVERAGE_REPORT.md](TEST_COVERAGE_REPORT.md).
