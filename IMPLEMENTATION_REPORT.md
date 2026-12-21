# Implementation Report — AI Learning & Quiz Platform Backend

**Database:** Supabase PostgreSQL 17 (`diwhwbaringdxnzvmnqb`) & Supabase Storage (`documents` bucket)  
**Stack:** Python 3.12 · FastAPI `0.166.0` · Pydantic v2 · SQLAlchemy `2.1.10` async (`asyncpg`) · `PyJWT` · `pypdf` · `python-docx` · `supabase`  
**Total OpenAPI Operations:** **67** (all registered under `/api/v1` plus `/` and `/health`)  
**Git State:** No files staged, committed, pushed, or branches modified.

---

## 1. Module Status Summary

| Module | Status | Notes |
|---|---|---|
| **Courses, topics, enrolments** | Newly implemented and tested | All 12 PDF endpoints live under `/api/v1` with learner enrolled-only scoping. |
| **Documents** | Already implemented & extended, tested | All 6 legacy `/api/v1/documents/*` routes preserved + 4 PDF endpoints added (`POST /courses/{id}/documents` returning `202` + `job_id`, `GET /courses/{id}/documents`, `GET /documents/{id}/chunks`, `POST /courses/{id}/search`). |
| **Quizzes & questions** | Newly implemented and tested | All 13 endpoints live (CRUD, generate `202`, regenerate `202`, publish `422` validation, unpublish, CSV/JSON export). |
| **Quiz attempts & automatic marking** | Newly implemented and tested | All 6 endpoints live (shuffled order, hidden answers until submit, duplicate attempt `409`, double submit `409`, server-side MCQ & normalized `fill_blank` marking). |
| **Assignments & submissions** | Newly implemented and tested | All 9 endpoints live (drafts hidden & `model_answer` never returned to learners, `is_late`, duplicate `409`, queues `grading` job, trainer final grade override). |
| **Tutor conversations** | Newly implemented and tested | All 5 endpoints live including SSE streaming (`token`, `citations`, `done`), ownership `404` isolation, real chunk citations, and `usage_events` logging. |
| **Background jobs & worker** | Newly implemented and tested | `GET /jobs/{job_id}` (creator or Admin only), `app/workers/job_worker.py` supporting all 5 job types (`ingest`, `quiz_generation`, `assignment_generation`, `grading`, `evaluation`), `FOR UPDATE SKIP LOCKED` concurrency safety, exponential backoff retries (max 3), stuck-job recovery after 10 minutes. |
| **Analytics & usage events** | Newly implemented and tested | All 4 endpoints live (`quiz analytics`, `weak-topics`, `me/progress`, `analytics/usage?month=YYYY-MM`) + `record_usage_event()` helper. |
| **Evaluation** | Newly implemented and tested | All 5 endpoints live (`eval-cases` CRUD list/create, trigger run `202`, list runs, run detail with per-case results). |
| **Organisation management** | Not implemented (out of scope) | Explicitly excluded per prompt; live Supabase DB has **0 org tables** and **0 `org_id` columns**. |
| **Auth / Login / Signup / Invites (B1)** | Not implemented (out of scope) | Reused Bearer JWT validation (`app/core/auth.py`) with role hierarchy (`super_admin` → `admin` → `trainer`, `learner`) against `public.users`. |

---

## 2. Existing Functionality Reused
- `app/db/base.py`, `app/db/session.py`, `app/db/dependencies.py` (`get_db` async session).
- `app/services/storage_service.py` (Supabase Storage upload/download/delete).
- `app/services/document_processor.py`, `chunking_service.py`, `document_processing_service.py`, `document_content_service.py`, `document_status_service.py`.
- `app/workers/document_worker.py` (`process_document`, invoked directly by `job_worker.py` for `ingest` jobs).
- Existing `app/api/documents.py` routes preserved untouched for backward compatibility.

---

## 3. Files Created & Modified

### Modified
- `app/core/config.py` — optional `JWT_SECRET_KEY`, `JWT_ALGORITHM`, and worker settings.
- `app/main.py` — exception handlers matching PDF error shape (`{"error": {"code", "message", "details"}}`), all 9 API v1 routers registered, `/health` DB connectivity check.
- `app/models/document.py` — removed ORM-level `ForeignKey` declarations causing `NoReferencedTableError`; DB enforces all FKs.
- `app/schemas/document.py` — added `DocumentUploadOut`, `ChunkOut`, `SearchRequest`, `SearchHit` (additive only).

### Created
- **Core:** `app/core/auth.py`, `app/core/errors.py`
- **Models:** `app/models/reference.py`, `app/models/quiz.py`, `app/models/attempt.py`, `app/models/assignment.py`, `app/models/tutor.py`, `app/models/job.py`, `app/models/evaluation.py`, `app/models/usage.py`
- **Schemas:** `app/schemas/common.py`, `app/schemas/course.py`, `app/schemas/job.py`, `app/schemas/quiz.py`, `app/schemas/attempt.py`, `app/schemas/assignment.py`, `app/schemas/tutor.py`, `app/schemas/analytics.py`, `app/schemas/evaluation.py`
- **Repositories:** `app/repositories/__init__.py`, `app/repositories/course_repository.py`, `app/repositories/document_repository.py`, `app/repositories/job_repository.py`, `app/repositories/quiz_repository.py`, `app/repositories/attempt_repository.py`, `app/repositories/assignment_repository.py`, `app/repositories/tutor_repository.py`, `app/repositories/analytics_repository.py`, `app/repositories/evaluation_repository.py`
- **Services:** `app/services/course_service.py`, `app/services/course_document_service.py`, `app/services/ai_provider.py`, `app/services/usage_service.py`, `app/services/job_service.py`, `app/services/quiz_service.py`, `app/services/marking_service.py`, `app/services/attempt_service.py`, `app/services/assignment_service.py`, `app/services/tutor_service.py`, `app/services/analytics_service.py`, `app/services/evaluation_service.py`
- **Routers:** `app/api/courses.py`, `app/api/course_documents.py`, `app/api/jobs.py`, `app/api/quizzes.py`, `app/api/attempts.py`, `app/api/assignments.py`, `app/api/tutor.py`, `app/api/analytics.py`, `app/api/evaluation.py`
- **Worker:** `app/workers/job_worker.py`
- **Reports:** `IMPLEMENTATION_REPORT.md`, `API_QA_REPORT.md`, `API_TEST_CASES.md`

---

## 4. Database Schema Inspection (Supabase)
- **0 destructive changes, 0 migrations needed.** All 25 tables already exist in `public` with constraints, indexes, and triggers:
  - `users`, `invitations`, `refresh_tokens`
  - `courses`, `topics`, `enrollments`
  - `documents`, `document_chunks` (`embedding vector(1536) NOT NULL` — omitted from ORM mapping because `pgvector` Python package is not installed)
  - `quizzes`, `questions`, `question_sources`, `attempts`, `attempt_answers`
  - `assignments`, `assignment_criteria`, `submissions`, `submission_scores`
  - `tutor_conversations`, `tutor_messages`, `tutor_message_citations`
  - `ai_jobs`, `eval_cases`, `evaluation_runs`, `evaluation_results`, `usage_events`
- **Organisation structures checked:** 0 organisation tables and 0 `org_id` columns exist in the live database.
- **Seeded data preservation:** All 21 tested tables matched exact pre-test row counts after QA cleanup.

---

## 5. AI Integration Handoff (`app/services/ai_provider.py`)
All 5 AI integration points use a clean adapter interface (`generate_tutor_answer`, `generate_quiz_questions`, `generate_assignment_draft`, `grade_submission_with_ai`, `evaluate_case_with_ai`):
- Currently backed by deterministic, **database-grounded** logic reading real `document_chunks`, `topics`, `assignment_criteria`, and `eval_cases` so every endpoint and worker job works end-to-end.
- No external LLM SDK / LangGraph / OpenAI / RAGAS / `pgvector` driver is installed in `venv`.
- The AI team can replace the function bodies in `app/services/ai_provider.py` (and wire `pgvector` in `course_document_service.search_course_chunks`) without changing routers, schemas, or DB models.

---

## 6. Bugs Discovered & Fixed
1. `NoReferencedTableError` on `documents` insert/delete — removed ORM-level `ForeignKey` declarations referencing external tables (`app/models/document.py`).
2. `questions_shape` CHECK constraint failure (`400`) — set `JSONB(none_as_null=True)` on nullable JSONB columns across `quiz.py`, `assignment.py`, `tutor.py`, `job.py`, `evaluation.py` so Python `None` writes SQL `NULL`.
3. Potential `NOT NULL` violation on unanswered `attempt_answers.answer` — omit unanswered rows on submit and report `is_correct=False`, `points_awarded=0` in `AttemptResult`.
4. Redundant trailing overlap chunk in `chunking_service.py` — added `if end >= len(cleaned_text): break`.
5. `StarletteDeprecationWarning` on `413` — replaced `HTTP_413_REQUEST_ENTITY_TOO_LARGE` with `HTTP_413_CONTENT_TOO_LARGE`.
6. Sync Supabase Storage calls blocking event loop — wrapped upload/download/delete in `asyncio.to_thread`.

---

## 7. Manual Actions / Remaining Configuration
1. Add `JWT_SECRET_KEY` (and optional `JWT_ALGORITHM=HS256`) to `.env` once B1's auth endpoints issue real access tokens.
2. Run the unified background worker via: `python -m app.workers.job_worker`.
3. Connect the AI team's LLM / LangGraph / RAGAS / `pgvector` implementations inside `app/services/ai_provider.py`, `app/services/course_document_service.py`, and chunk embedding persistence in `app/workers/document_worker.py`.
4. Review changes with `git status` and `git diff` before committing and pushing.
