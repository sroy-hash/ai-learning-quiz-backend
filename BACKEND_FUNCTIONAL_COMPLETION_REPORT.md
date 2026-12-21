# Backend Functional Completion Report

## 1. Prioritized Functional Issues Found & Fixed

| Priority | File(s) | Confirmed Issue | Impact on Frontend Integration | Fix Applied | Verification |
|---|---|---|---|---|---|
| **P0** | [app/main.py](app/main.py) | `CORSMiddleware` was missing even though `CORS_ORIGINS` existed in `config.py` and `.env`. | Every browser request from `http://localhost:3000` (React/Next.js) was blocked by CORS. | Added `CORSMiddleware` configured from comma-separated `settings.CORS_ORIGINS`. | **PASS** — preflight returns `access-control-allow-origin: http://localhost:3000`. |
| **P1** | [app/main.py](app/main.py) | `app/api/documents.py` raised `HTTPException(detail={"error": ...})`, returning `{"detail": {"error": {...}}}` while all other routers returned `{"error": {...}}`. | Frontend needed two different error-parsing paths. | Added `StarletteHTTPException` handler in `app/main.py` to unwrap `{"error": ...}` at the top level (without rewriting `documents.py`). | **PASS** — `404` on `/api/v1/documents/{id}` returns top-level `{"error": {"code": "not_found", ...}}`. |
| **P1** | [app/api/documents.py](app/api/documents.py), [app/schemas/document.py](app/schemas/document.py) | `POST /api/v1/documents/{document_id}/retry` reset `status="uploaded"` without creating an `ai_jobs` row. | `app/workers/job_worker.py` would never pick up retried documents and frontend had no `job_id` to poll. | Enqueued an `ingest` job in the same DB transaction on retry and added optional `job_id: UUID \| None = None` to `DocumentStatusResponse`. | **PASS** — returns `status="uploaded"`, `error_message=None`, and a non-null `job_id`. |
| **P2** | [app/main.py](app/main.py) | OpenAPI description still said `"65 protected operations"` and `"Only / and /health are public"`. | Minor documentation mismatch in Swagger UI. | Updated to accurately state **71 protected** and **4 public** (`/`, `/health`, `/api/v1/auth/signup`, `/api/v1/auth/login`). | **PASS** — confirmed in `app.openapi()["info"]["description"]`. |

---

## 2. Workflows Checked — No Blocking Bugs Found
- **Auth & Roles:** Signup (`201`, forced `learner`, Argon2id), Login (`200`, generic `401`, inactive `403`), `PATCH /users/{id}/role` (`admin`/`super_admin` rules).
- **Organizations:** All 5 CRUD endpoints live against `public.organizations` (`super_admin` only).
- **Courses, Topics & Enrolments:** Complete CRUD, filtering, pagination, and course scoping.
- **Documents:** Upload (course `202` + `ingest` job & legacy `201`), PDF/DOCX/TXT/MD extraction, chunking, status, retry (now queues `ingest`), deletion (DB first, then Storage), chunk listing, debug search.
- **Quizzes & Attempts:** CRUD, generation job (`202`), publish validation (`422`), unpublish, CSV/JSON export, shuffled attempts, hidden answers until submit, server-side auto-marking, double-submit protection (`409`).
- **Assignments & Submissions:** CRUD, generation job (`202`), publish, `model_answer` hidden from learners, submission (`201` + `grading` job), trainer grade override.
- **Tutor Conversations:** Create, list own, detail, SSE streaming (`token`, `citations`, `done`), delete.
- **Background Worker & Jobs:** `GET /jobs/{job_id}`, all 5 job types, `FOR UPDATE SKIP LOCKED`, exponential backoff retries, stuck-job recovery.
- **Analytics & Evaluation:** Quiz analytics, weak topics, `/me/progress`, `/analytics/usage`, eval-cases, evaluation runs & results.

---

## 3. Known Limitations (Intentionally Not Changed)
- External LLM / LangGraph / RAGAS / `pgvector` integrations are still deterministic, DB-grounded adapters in `app/services/ai_provider.py` (no external SDKs/keys installed).
- `document_chunks` embedding rows are not inserted on ingest because `embedding` is `vector(1536) NOT NULL`.
- No database schema changes, no seeded record modifications, and no Git commits/pushes were performed.
