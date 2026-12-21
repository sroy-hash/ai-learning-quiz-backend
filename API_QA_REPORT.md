# API QA Report — Read-Only Supabase & Isolated RBAC Run

## Summary Metrics

| Metric | Result |
|---|---|
| Total registered OpenAPI operations | 67 |
| GET operations tested LIVE (strict `SET TRANSACTION READ ONLY` on Supabase) | 30 (73 checks) |
| Write operations tested via ISOLATED MOCKS (`FakeDB`, zero DB writes) | 37 (109 checks incl. RBAC) |
| AI / marking unit tests | 7 |
| Total checks executed in this run | 189 |
| Passed | 189 |
| Failed | 0 |
| Pass percentage | 100.0% |
| Blocked operations | 0 (see external-dependency caveats below) |
| Untested operations | 0 (67/67 accounted for) |

> **Read-only guarantee:** Every live test in `qa_readonly_live.py` executed inside a PostgreSQL `SET TRANSACTION READ ONLY` transaction and performed only `GET` HTTP requests. Every `POST`/`PUT`/`PATCH`/`DELETE` test ran inside `qa_isolated_suite.py` using an in-memory `FakeDB` and mocked Storage — zero writes were sent to Supabase.

## Live vs Mocked Breakdown

| Category | Count | Passed | Failed | Execution Mode |
|---|---|---|---|---|
| Live read-only GET + RBAC (Supabase) | 73 | 73 | 0 | Live PostgreSQL (`SET TRANSACTION READ ONLY`) + signed HS256 JWTs |
| Isolated RBAC negative matrix (`401`/`403`/`404`/`202`) | 74 | 74 | 0 | Mocked `FakeDB` |
| Isolated write-endpoint positive/validation flows | 35 | 35 | 0 | Mocked `FakeDB` + mocked Storage |
| Marking & AI adapter unit tests | 7 | 7 | 0 | Pure Python unit tests |

## Caveats & Remaining Prerequisites

- **Live LLM / RAGAS / `pgvector`:** External AI SDKs and API keys are not installed/configured; AI handoff functions in `app/services/ai_provider.py` run deterministic DB-grounded logic.
- **Token issuance (`/auth/login`, `/auth/signup`):** B1 auth endpoints are not built yet; live read-only tests signed real HS256 JWTs using an ephemeral test secret against existing Supabase `public.users` rows.
- **Organisation tables:** Confirmed 0 org tables and 0 `org_id` columns in Supabase; multi-org isolation is N/A and org management is excluded per scope.
- **Production `JWT_SECRET_KEY`:** Must be set in `.env` before deploying.

## Key Security Fixes Verified

1. **Closed unauthenticated legacy `/api/v1/documents/*` endpoints** — all 6 routes now require `require_staff` (`super_admin`, `admin`, `trainer`) and enforce trainer course scope (`401` unauth, `403` learner, `404` cross-course trainer).
2. **Centralized RBAC module (`app/core/rbac.py`)** — added `require_admin`, `require_staff`, `require_learner`, `require_any_role`, `ensure_course_access()`, `can_access_course()`, `build_course_scope_condition()`, and `get_accessible_course_ids_for_user()`.
3. **Trainer course-scope isolation across all modules** — verified `trainer2` receives `404` on Course 1 courses, topics, enrollments, documents, chunks, quizzes, exports, attempts, assignments, submissions, analytics, and eval-cases; `trainer4` (owns 0 courses) sees `total=0` on `GET /courses`.
4. **Learner data isolation** — unenrolled learners get `404`, draft quizzes/assignments hidden, quiz answer keys (`GET /quizzes/{id}`) return `403`, assignment `model_answer` is always `None` for learners, and cross-learner attempts/conversations/jobs return `404`.
