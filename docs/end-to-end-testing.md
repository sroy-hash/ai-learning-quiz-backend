# End-to-End Testing Summary

## Commands (run inside `ai-dev`)

```bash
docker exec -e JWT_SECRET=test-secret-of-at-least-32-characters-long ai-dev python -m compileall -q app
docker exec -e JWT_SECRET=test-secret-of-at-least-32-characters-long ai-dev python -m pip check
docker exec -e JWT_SECRET=test-secret-of-at-least-32-characters-long ai-dev python -m pytest tests/ -q -rs
```

## Latest Verified Result (against `ai-postgres-test`, `pgvector/pgvector:pg16`)

- `alembic upgrade head` → `alembic downgrade base` → `alembic upgrade head`: **passed**
- `python -m compileall -q app`: **0 errors**
- `python -m pip check`: **No broken requirements found**
- `python -m pytest tests/ -q -rs` (with `DATABASE_URL=postgresql+asyncpg://ai_test:ai_test_local@ai-postgres-test:5432/ai_learning_test`): **310 passed, 1 skipped, 0 failed** in 8.78s
  - Only skip: `tests/tutor/test_llm_connection.py:90` (opt-in live LLM test via `RUN_REAL_LLM_TESTS=1`).
- `git diff --check`: **clean**

## Real Worker Runtime Coverage (`tests/test_worker_runtime_pg.py`)

Uses controlled LLM doubles with deterministic **1536-dimensional** embeddings and executes real FastAPI endpoints, `ai_jobs` claiming (`FOR UPDATE SKIP LOCKED`), `process_job()`, and real SQLAlchemy adapters against `ai-postgres-test`:

- Upload → `ingest` worker → `document_chunks` (1536d) + `documents.status = 'ready'`
- `quiz_generation` worker → `quizzes` (draft) + `questions` + `question_sources`
- Single-question `regenerate_question()` → updates only target question & sources; preserves sibling
- `assignment_generation` worker → `assignments` (draft) + `assignment_criteria`; hides criteria/model answer from learners; blocks unenrolled learners (`404`)
- Assignment submit (unenrolled blocked `404`) → `grading` worker → `submission_scores` (`ai_score` only) → trainer final grade
- Tutor API (cross-user `403`, unenrolled `404`) → validated SSE (`token`, `citations`, `done`) + persisted sanitized user message, `grounded`, `guardrail_flags`, and `tutor_message_citations`
- `evaluation` worker → `evaluation_runs` (`completed`) + `evaluation_results`
- Worker rejects missing `created_by` (no `course_id` fallback)

## Coverage Categories

- **Single-org & isolation regressions (`tests/test_single_org_and_isolation.py`):** Verifies zero `org_id` / `organization_id` / `organisation_id` parameters across 22 public AI/usage interfaces via `inspect.signature`, verifies cross-course/wrong-topic/unready chunk exclusion, and verifies `MCPPrincipal` role & course isolation.
- **Deterministic AI layer tests (`tests/ai/`, `tests/tutor/`):** Ingestion, prompt-injection upload scan, hybrid retrieval/RRF/topic adapter, quiz generation/repair/balance/30-question batching, assignment generation & grading guardrails, tutor mandatory grounding/citations/SSE order/memory, evaluation dataset & RAGAS runner, and MCP discovery/invocation.
- **Deterministic backend integration tests (`tests/test_schema.py`, `tests/test_app.py`, `tests/test_auth_schemas.py`, `tests/test_full_integration_backend.py`):** 25-table v2 metadata parity, zero `org_id` columns, 1536d vector columns, normalized junction tables, OpenAPI route surface, single-org JWT + 4-role RBAC, `usage_events.kind` mapping, unified `ai_jobs` dispatcher, and MCP SQL adapters.
- **DB-backed tests (auto-skipped; no PostgreSQL container/image available locally):** 4 tests in `tests/test_schema.py` and 6 API lifecycle tests in `tests/test_{attempts,courses,documents,quizzes}.py`.
- **Opt-in live model test (auto-skipped without `RUN_REAL_LLM_TESTS=1`):** `tests/tutor/test_llm_connection.py:90`.
