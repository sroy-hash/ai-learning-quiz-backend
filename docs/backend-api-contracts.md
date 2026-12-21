# Backend API Contracts (`/api/v1`)

All endpoints except `/health` and public `/auth/*` routes require `Authorization: Bearer <access_token>`.
JWT access tokens contain `sub` (`user_id`), `role` (`super_admin | admin | trainer | learner`), `iat`, and `exp` (no `org_id`).

## Route Surface

| Area | Method & Path | Access |
|---|---|---|
| Health | `GET /api/v1/health` | Public |
| Auth | `POST /api/v1/auth/login` | Public |
| Auth | `POST /api/v1/auth/refresh` | Public |
| Auth | `POST /api/v1/auth/logout` | Authenticated |
| Auth | `GET /api/v1/auth/me` | Authenticated |
| Auth | `POST /api/v1/auth/accept-invite` | Public |
| Courses | `GET/POST /api/v1/courses` | Auth / Staff |
| Courses | `GET/PATCH/DELETE /api/v1/courses/{course_id}` | Enrolled / Staff |
| Topics | `GET/POST /api/v1/courses/{course_id}/topics` | Enrolled / Staff |
| Enrollments | `GET/POST /api/v1/courses/{course_id}/enrollments` | Staff |
| Documents | `POST/GET /api/v1/courses/{course_id}/documents` | Staff |
| Documents | `GET/DELETE /api/v1/documents/{document_id}` | Staff |
| Documents | `POST /api/v1/documents/{document_id}/retry` | Staff |
| Documents | `GET /api/v1/documents/{document_id}/chunks` | Staff |
| Retrieval | `POST /api/v1/courses/{course_id}/search` | Staff |
| Quizzes | `GET /api/v1/courses/{course_id}/quizzes` | Enrolled / Staff (learners see `published` only) |
| Quizzes | `POST /api/v1/courses/{course_id}/quizzes/generate` | Staff (`202` + `ai_jobs` row) |
| Quizzes | `GET/PUT/DELETE /api/v1/quizzes/{quiz_id}` | Staff (learners get `published` only on `GET`) |
| Quizzes | `POST /api/v1/quizzes/{quiz_id}/publish` | Staff |
| Quizzes | `POST /api/v1/quizzes/{quiz_id}/unpublish` | Staff |
| Quizzes | `GET /api/v1/quizzes/{quiz_id}/export` | Staff (CSV with formula-injection escaping) |
| Attempts | `POST /api/v1/quizzes/{quiz_id}/attempts` | Enrolled |
| Attempts | `PUT /api/v1/attempts/{attempt_id}/answers` | Owner |
| Attempts | `POST /api/v1/attempts/{attempt_id}/submit` | Owner |
| Attempts | `GET /api/v1/attempts/{attempt_id}` | Owner / Staff |
| Assignments | `POST /api/v1/courses/{course_id}/assignments/generate` | Staff (`202`) |
| Assignments | `GET /api/v1/courses/{course_id}/assignments` | Enrolled / Staff |
| Assignments | `GET /api/v1/assignments/{assignment_id}` | Enrolled / Staff (`model_answer` & criteria hidden from learners) |
| Assignments | `POST /api/v1/assignments/{assignment_id}/publish` | Staff |
| Assignments | `POST /api/v1/assignments/{assignment_id}/submissions` | Enrolled (`202` grading job) |
| Assignments | `GET /api/v1/assignments/{assignment_id}/submissions` | Staff |
| Assignments | `PATCH /api/v1/submissions/{submission_id}/grade` | Staff (enforces `max_marks`) |
| Tutor | `POST/GET /api/v1/courses/{course_id}/tutor/conversations` | Enrolled / Staff |
| Tutor | `GET/DELETE /api/v1/tutor/conversations/{conversation_id}` | Owner |
| Tutor | `POST /api/v1/tutor/conversations/{conversation_id}/messages` | Owner (buffered-validated SSE: `token`, `citations`, `done`) |
| Jobs | `GET /api/v1/jobs/{job_id}` | Authenticated |
| Evaluation | `GET/POST /api/v1/courses/{course_id}/eval-cases` | Staff |
| Evaluation | `POST /api/v1/courses/{course_id}/evaluations` | Staff (`202`) |
| Evaluation | `GET /api/v1/evaluations` | Staff |
| Analytics | `GET /api/v1/analytics/quizzes/{quiz_id}` | Staff |
| Analytics | `GET /api/v1/analytics/courses/{course_id}/weak-topics` | Staff |
| Analytics | `GET /api/v1/me/progress` | Authenticated |
| Analytics | `GET /api/v1/analytics/usage` | Staff |

Obsolete `/api/v1/orgs/*` routes are unmounted and no longer part of the contract.
