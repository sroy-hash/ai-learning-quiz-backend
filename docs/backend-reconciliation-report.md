# Backend Reconciliation Report (`backend-reconciliation`)

**Date:** 2026-12-23
**Branch:** `backend-reconciliation`
**Baseline:** `full-integration` at `5438d6c` (`329 passed, 1 intentionally skipped`)
**Reference Branches Audited (not blindly merged):**
- `origin/backend-sudeep` (`4478ee9` — `feat: integrate AI ingestion and pgvector retrieval`)
- `origin/backend-krishna` (`2ecffa3` — `added frontend integration files`, `72ff54d` — `implemented whole backend`)
- `origin/full-integration` (`5438d6c`)
- `origin/ai-integration` (already integrated prior to `full-integration`)

---

## 1. Executive Summary

This reconciliation consolidates the strongest, tested backend improvements from both `origin/backend-sudeep` and `origin/backend-krishna` into the unified `backend-reconciliation` branch while:
- Preserving the **canonical AI layer** (`app/ai/` — LLM adapters, ingestion, hybrid retrieval, quiz generation/judging/repair, assignment generation/grading, tutor grounding/citations, guardrails, evaluation, MCP).
- Preserving the **authoritative single-organisation v2 schema** (`docs/project-reference/01_schema.sql`, 25 application tables, `vector(1536)`, zero `org_id` columns, zero `org_id=course_id` hacks).
- Hardening and chaining the **6 opt-in live PostgreSQL workflow scripts** into a reusable, production-safe suite (`177ad2d`).
- Closing **4 real course-scoped authorization gaps** (`app/api/assignments.py` publish/list/grade, `app/services/documents.py` `_require`).
- Adding **comma-separated CORS origin configuration** (no wildcard `*`) and generating an authoritative **`docs/openapi.json` (65 operations)** directly from the unified FastAPI application.

---

## 2. Hardened Live PostgreSQL Suite (Commit `177ad2d`)

All 6 previously untracked `live_postgres_*.py` scripts were reviewed, hardened, and committed separately with a shared helper and sequential runner:
- `tests/ai/integration/live_postgres_common.py` — requires `RUN_LIVE_POSTGRES_TESTS=1`, validates `JWT_SECRET` (>= 32 chars), rejects production/staging/managed database hosts (`supabase`, `neon`, `rds`, etc.), requires DB name suffix `_live` or `_test`, provides synthetic user creation, `claim_and_run_job()`, and JSON state chaining (`LIVE_PG_STATE_FILE`).
- `tests/ai/integration/live_postgres_ingestion.py` — creates isolated course/topic, uploads `python_basics.md`, executes real `ingest` job, asserts `ready`, ordered chunks, 1536-dim vectors, and real pgvector semantic search.
- `tests/ai/integration/live_postgres_quiz.py` — verifies draft quiz, exact question count, 4 distinct options, valid `correct_index`, non-empty explanation, 1536-dim embedding, and course-scoped `QuestionSource` rows.
- `tests/ai/integration/live_postgres_attempt.py` — verifies unenrolled learner block (404), enrollment, answer-key redaction (`correct_index`/`explanation` absent), answer submission, and exact scoring.
- `tests/ai/integration/live_postgres_assignment.py` — verifies learner redaction (`model_answer`/`criteria` absent), grades both a **relevant** submission and an **irrelevant** submission, asserting `relevant_total > 0` and `irrelevant_total < relevant_total`.
- `tests/ai/integration/live_postgres_tutor.py` — verifies SSE events (`token`, `citations`, `done`), `grounded=True`, course-scoped citations, expected keywords (`def`, `return`), and exact refusal on unsupported Mars question.
- `tests/ai/integration/live_postgres_evaluation.py` — verifies eval-case creation, run completion, `error_count == 0`, non-empty answers/contexts/metrics.
- `tests/ai/integration/run_live_postgres_suite.py` — sequential CLI runner with `--steps` selection and temporary state file.

> Note: Fixed `c.max_score` -> `c.max_marks` in `live_postgres_assignment.py` during reconciliation to match the canonical `AssignmentCriterion` ORM model. These expensive live-model tests are strictly opt-in and were **not** executed automatically.

---

## 3. Audit of `origin/backend-sudeep` (`4478ee9`)

| Area | Sudeep (`4478ee9`) | Action Taken |
|---|---|---|
| `app/ai/*` | Older snapshot with `org_id` assumptions | **Excluded** — canonical `app/ai/` preserved untouched. |
| `app/services/storage.py` | Added `upload_root()` read-only `/data/uploads` fallback to `./uploads` | **Integrated** while preserving our SHA-256 `content_hash` and `course_id` scoping. |
| `app/repositories/chunks.py` | Added `_execute_serially()` session lock and `EMBEDDING_DIM` validation in `vector_search()` | **Integrated** both protections into `app/repositories/chunks.py`. |
| `app/services/documents.py` | Orphaned file cleanup on DB failure | **Verified already present**; additionally enforced `require_course(session, user, doc.course_id)` inside `_require()` to close cross-course document access gaps. |
| `tests/test_upload_api.py` | Isolated Swagger/OpenAPI multipart test, upload 202 + job, 401/403/404/415/413, DB failure file cleanup, read-only fallback | **Integrated** (adapted to single-org v2 without `org_id`). |
| `tests/test_vector_integration.py` | Uses `org_id` fakes and `app/repositories/ai_ingestion.py` | **Superseded** by `tests/test_worker_runtime_pg.py` (real PostgreSQL runtime tests across all 8 flows) and `tests/test_single_org_and_isolation.py`. |

---

## 4. Audit of `origin/backend-krishna` / Anurag (`2ecffa3`, `72ff54d`)

**Important:** Anurag's `app/services/ai_provider.py` contains deterministic placeholder AI adapters and was **NOT** integrated. All AI workflows continue executing the real `app/ai/` pipelines via `app/services/job_handlers.py` and `app/api/tutor.py`.

### Endpoint-by-Endpoint Comparison (Anurag: 75 ops vs Unified: 65 ops)

| Functional Area | Unified App (`backend-reconciliation`) | Anurag (`origin/backend-krishna`) | Notes / Action |
|---|---|---|---|
| 1. Health / Root | `GET /api/v1/health` | `GET /`, `GET /health` | Canonical `/api/v1/health` retained. |
| 2. Auth & Roles | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/accept-invite` | `POST /auth/login`, `POST /auth/signup`, `PATCH /users/{user_id}/role` | Unified uses invite-based auth with refresh/logout revocation; open `signup` intentionally not enabled without product approval. |
| 3. Organizations | *None (single-org v2)* | 5 `/organizations` CRUD endpoints | **Intentionally excluded** until revised multi-tenant schema is approved. |
| 4. Courses | `GET/POST /courses`, `GET/PATCH/DELETE /courses/{course_id}` | Same (5 ops) | Matched. |
| 5. Topics | `GET/POST /courses/{course_id}/topics`, `PATCH/DELETE /topics/{topic_id}` | Same (4 ops) | Matched. |
| 6. Enrollments | `GET/POST /courses/{course_id}/enrollments`, `DELETE /courses/{course_id}/enrollments/{user_id}` | Same (3 ops) | Matched. |
| 7. Documents | `GET/POST /courses/{course_id}/documents`, `GET/DELETE /documents/{id}`, `GET /documents/{id}/chunks`, `POST /documents/{id}/retry` | Same + legacy `/documents/`, `/documents/upload`, `/documents/{id}/status` | Canonical course-scoped endpoints retained; `GET /documents/{id}` already returns status/error/chunk_count. |
| 8. Course Search | `POST /courses/{course_id}/search` | Same | Backed by real `HybridRetriever`. |
| 9. Quizzes | `GET /courses/{id}/quizzes`, `POST /courses/{id}/quizzes/generate`, `GET/PUT/DELETE /quizzes/{id}`, questions CRUD, `publish`, `unpublish`, `export` | Same + manual `POST /courses/{id}/quizzes` | Documented manual create delta for frontend coordination. |
| 10. Question Regeneration | `POST /quizzes/{id}/questions/{qid}/regenerate` | Same | Real `regenerate_question()` via worker. |
| 11. Attempts & Marking | `GET/POST /quizzes/{id}/attempts`, `GET /attempts/{id}`, `PUT /attempts/{id}/answers`, `POST /attempts/{id}/submit`, `GET /me/attempts` | Same (6 ops) | Matched. |
| 12. Assignments | `GET /courses/{id}/assignments`, `POST /courses/{id}/assignments/generate`, `GET /assignments/{id}`, `POST /assignments/{id}/publish` | Same + `POST /courses/{id}/assignments`, `PUT /assignments/{id}` | **Fixed** missing `require_course()` on `publish_assignment`. Manual create/edit noted for follow-up. |
| 13. Submissions & Grading | `GET/POST /assignments/{id}/submissions`, `PATCH /submissions/{id}/grade` | Same (3 ops) | **Fixed** missing `require_course()` on `list_submissions` and `grade_submission`. |
| 14. Tutor & SSE | `GET/POST /courses/{id}/tutor/conversations`, `GET/DELETE /tutor/conversations/{id}`, `POST /tutor/conversations/{id}/messages` | Same (5 ops) | Real grounded LangGraph tutor + SSE (`token`, `citations`, `done`). |
| 15. Background Jobs | `GET /jobs/{job_id}` | Same (1 op) | Real worker handles all 5 job types. |
| 16. Analytics & Usage | `GET /analytics/courses/{id}/weak-topics`, `GET /analytics/quizzes/{id}`, `GET /analytics/usage`, `GET /me/progress` | Same (4 ops) | Matched. |
| 17. Evaluation | `GET/POST /courses/{id}/eval-cases`, `POST /courses/{id}/evaluations`, `GET /evaluations`, **`GET /evaluations/{run_id}` (added)** | Same (5 ops) | **Integrated** `GET /api/v1/evaluations/{run_id}` returning run metadata + per-case results. |

---

## 5. Frontend Compatibility, CORS, and OpenAPI

- **`app/core/config.py`**: added `cors_origins: str = "http://localhost:5173,http://localhost:3000"` and `parsed_cors_origins()` which parses comma-separated origins, strips whitespace/trailing slashes, deduplicates, and **rejects wildcard `*`**.
- **`app/main.py`**: wired `CORSMiddleware` to `settings.parsed_cors_origins()` with `allow_credentials=True`.
- **`docs/openapi.json`**: regenerated directly from the live unified FastAPI application (**65 operations**, zero `/organizations` routes, includes `/api/v1/evaluations/{run_id}`).
- **`tests/test_cors_and_openapi.py`**: added regression tests verifying comma-separated parsing, wildcard blocking, preflight allow for `localhost:5173`/`localhost:3000`, preflight deny for untrusted origins, and OpenAPI contract invariants.

---

## 6. Multi-Organisation (`org_id`) Restoration Blueprint (Documentation Only)

Per strict architecture constraints, **no speculative `organizations` table or `org_id` columns were added**. When the authoritative revised multi-tenant schema is approved, the following layers must be updated atomically:

1. **Database & Migrations (`migrations/`, `app/models/`)**:
   - Add `organizations` table (and `memberships` if multi-org membership per user is required).
   - Add non-null `org_id` FK (with backfill strategy for existing single-org Nisum rows) to: `users` (or memberships), `courses`, `topics`, `enrollments`, `documents`, `document_chunks`, `quizzes`, `questions`, `attempts`, `assignments`, `submissions`, `tutor_conversations`, `ai_jobs`, `usage_events`, `eval_cases`, `evaluation_runs`.
   - Composite indexes and RLS policies (`app.current_org_id`) must scope every query and pgvector search by `org_id`.
2. **Auth & RBAC (`app/core/security.py`, `app/core/dependencies.py`, `app/api/auth.py`)**:
   - Include `org_id` claim in JWT access/refresh tokens; validate active membership on every request.
   - Distinguish platform-level `super_admin` from org-scoped `admin`/`trainer`/`learner`.
3. **Repositories & Services (`app/repositories/`, `app/services/`)**:
   - Thread `org_id: UUID` from `CurrentUser` into every repository query, `require_course()`, `enqueue_job()`, and storage path prefix (`<upload_root>/<org_id>/<course_id>/`).
4. **AI Pipelines (`app/ai/`)**:
   - Restore explicit `org_id` parameters on: `ingest_document()`, `HybridRetriever.retrieve()`, `ChunkRepository`, `generate_quiz()`, `regenerate_question()`, assignment generation/grading, tutor execution/streaming, `usage.py` event logging, evaluation runner, and MCP dependency contracts.
   - **Never** substitute `course_id` for `org_id`.
5. **Workers & Jobs (`app/worker.py`, `app/services/job_handlers.py`)**:
   - Persist `org_id` on `ai_jobs`, validate resource ownership within the job's `org_id` before executing any handler, and attribute LLM `usage_events` to `org_id`.
6. **Migration & Backfill Decisions Needed**:
   - Confirm whether users can belong to multiple organizations (requires `memberships`) or exactly one (`users.org_id`).
   - Assign a single canonical backfill UUID for existing single-org data via an explicit data migration (not hardcoded in app code).
   - Confirm whether `eval_cases`/analytics rollups are per-org or platform-global.

---

## 7. Preserved AI Layer & Local Model Configuration

All real AI pipelines remain intact and wired to backend workers/routes:
- Shared LLM layer (`app/ai/llm/`): Azure OpenAI, OpenAI, Anthropic, Ollama
- Local development model configuration preserved:
  - `CHAT_MODEL=gemma3:4b`
  - `JUDGE_MODEL=gemma3:4b`
  - `EMBEDDING_MODEL=qwen3-embedding:4b`
  - `OLLAMA_EMBEDDING_DIMENSIONS=1536`
- Large-scale quiz judging batching (`DEFAULT_JUDGE_BATCH_SIZE=3`), concise verdict schema, bounded truncation recovery, and dynamic Python keyword casing check preserved from `5438d6c`.
- **Known live status:** The opt-in 30-question live benchmark has **not** passed and was **not** run in this reconciliation session.

---

## 8. Files Changed in Reconciliation

- `app/core/config.py` — comma-separated `cors_origins` + `parsed_cors_origins()`
- `app/main.py` — `CORSMiddleware` uses `settings.parsed_cors_origins()`
- `app/services/storage.py` — `upload_root()` read-only fallback
- `app/repositories/chunks.py` — `_execute_serially()` lock + `EMBEDDING_DIM` validation
- `app/services/documents.py` — `require_course()` inside `_require()`
- `app/api/assignments.py` — `require_course()` on `publish_assignment`, `list_submissions`, `grade_submission`
- `app/repositories/evaluation.py` & `app/api/evaluation.py` — added `GET /api/v1/evaluations/{run_id}`
- `docs/openapi.json` — regenerated from unified FastAPI app (65 operations)
- `tests/test_upload_api.py` — adapted from Sudeep to single-org v2
- `tests/test_cors_and_openapi.py` — CORS & OpenAPI contract tests
- `tests/ai/integration/live_postgres_*.py` & `run_live_postgres_suite.py` — hardened & chained (committed separately at `177ad2d`; `max_marks` fix in follow-up commit)
- `docs/backend-reconciliation-report.md` — this report

---

## 9. Final Focused Review Hardening

Following the initial reconciliation (`337 passed, 1 skipped`), five targeted fixes were applied without touching `app/ai/`, migrations, or database architecture:

1. **CORS backward compatibility** ([app/core/config.py](file:///Users/tbkumar/ai-learning-quiz-backend/app/core/config.py), `.env.example`, `tests/test_cors_and_openapi.py`):
   - Explicit `CORS_ORIGINS` takes precedence over legacy `CORS_ORIGIN`.
   - When `CORS_ORIGINS` is unset, `CORS_ORIGIN` is honored.
   - When neither is configured, defaults to `http://localhost:5173,http://localhost:3000`.
   - Wildcard origins (`*` and patterns containing `*`) raise `ValueError` after normalization.
2. **Storage writability & environment gating** ([app/services/storage.py](file:///Users/tbkumar/ai-learning-quiz-backend/app/services/storage.py), `tests/test_upload_api.py`):
   - `_ensure_writable_dir()` verifies actual write access with a temporary probe file (unlinked immediately), not just `mkdir`.
   - Fallback to `./uploads` is permitted **only** when `ENVIRONMENT` is explicitly `dev`/`development`/`local` and `UPLOAD_DIR` is the default `/data/uploads`.
   - Production defaults (`environment="production"`) fail clearly with `RuntimeError`.
   - Always returns a resolved absolute path shared by API and worker (with warning log if dev fallback is used).
3. **Authorization regression fix** ([app/services/courses.py](file:///Users/tbkumar/ai-learning-quiz-backend/app/services/courses.py), `tests/test_reconciliation_authz_and_eval.py`):
   - `require_course()` now rejects non-owner trainers (`user.role == "trainer" and course.created_by != user.user_id`) with `403 Forbidden`, while course owners and admins retain access.
   - Verified across `publish_assignment`, `list_submissions`, `grade_submission`, `get_document`, `list_chunks`, `retry`, and `delete_document`.
4. **Evaluation detail endpoint verification** (`tests/test_reconciliation_authz_and_eval.py`):
   - Verified `GET /api/v1/evaluations/{run_id}` returns `200` with run metadata and results for admins, `404` for nonexistent runs, `403` for trainers/learners, and `401` when unauthenticated.
5. **Live PostgreSQL explicit allowlist** ([tests/ai/integration/live_postgres_common.py](file:///Users/tbkumar/ai-learning-quiz-backend/tests/ai/integration/live_postgres_common.py), `tests/test_reconciliation_authz_and_eval.py`):
   - Replaced blacklist checks with explicit allowlists: schemes `{"postgresql", "postgresql+asyncpg"}`, hosts `{"localhost", "127.0.0.1", "::1", "ai-postgres-test"}`, databases `{"ai_learning_test", "ai_learning_live"}`.

**Final automated verification (`ai-dev` + `ai-postgres-test`):**
- `python -m compileall -q app`: passed
- `python -m pip check`: `No broken requirements found.`
- `pytest tests/ -q -rs`: **`355 passed, 1 skipped in 7.12s`** (+18 regression tests)
