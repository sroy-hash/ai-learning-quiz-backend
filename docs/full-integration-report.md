# Full Integration Report

Branch: `full-integration`
Recovery checkpoint: `safety/pre-full-integration-20261221` (`b3c7e1e`)

## What Was Integrated

1. **AI layer (`ai-integration` at `b3c7e1e`)** — Preserved unchanged in behavior: shared LLM module (`app/ai/llm/`), ingestion pipeline (`app/ai/ingestion/`), hybrid retrieval (`app/ai/retrieval/`), LangGraph quiz generation (`app/ai/quiz/`), assignment generation & grading (`app/ai/assignments/`), AI tutor (`app/ai/tutor/`), guardrails (`app/ai/guardrails/`), evaluation/RAGAS runner (`app/ai/evaluation/`), and MCP server (`app/ai/mcp_server/`).
2. **Backend foundation (`origin/backend-sudeep`, merge commit `3e1c734`)** — Single FastAPI application (`app/main.py`), configuration, error handlers, rate limiting, security, routers, services, repositories, and Alembic setup. Conflicts in `.env.example` and `pyproject.toml` were resolved by keeping both AI and backend settings/dependencies.
3. **Finalized single-organisation schema (`docs/project-reference/01_schema.sql` v2 — Nisum)** — All 25 ORM tables rewritten to match `01_schema.sql` verbatim with zero `organizations`/`memberships` tables and zero `org_id` columns. Replaced multi-tenant migrations `0001_accounts.py`–`0007_evaluation.py` with a single baseline migration `migrations/versions/0001_v2_single_org_schema.py`.
4. **Document handling & content-hash deduplication** — Folded SHA-256 `content_hash` deduplication (`409 Conflict` per course) and `chunk_count`/`error_message` handling into `app/services/storage.py`, `app/repositories/documents.py`, and `app/services/documents.py` (without copying duplicate definitions from `origin/backend-krishna`'s Supabase helper).
5. **Backend-to-AI wiring** —
   - `app/services/documents.py:search()` wired to the shared `HybridRetriever` + `ChunkRepository`.
   - `app/repositories/usage.py` maps all internal AI `caller` names strictly onto the 7 DB `usage_events.kind` values (`embedding`, `rerank`, `quiz_generation`, `assignment_generation`, `grading`, `tutor`, `evaluation`).
   - `app/services/job_handlers.py` and `app/worker.py` implement one unified `ai_jobs` dispatcher covering all 5 job types (`ingest`, `quiz_generation`, `assignment_generation`, `grading`, `evaluation`) using `FOR UPDATE SKIP LOCKED`.
   - `app/ai/mcp_server/backend_adapters.py` provides SQL repository adapters for the MCP server.

## Intentionally Preserved / Not Modified

- `docs/project-reference/`, `demo_quiz.py`, `tests/ai/integration/live_fill_blank.py`, and `tests/ai/integration/live_multiple_questions.py` remain untracked and uncommitted.
- Original branches (`ai-integration`, `origin/backend-sudeep`, `origin/backend-krishna`) were not modified or pushed.
- `app/ai/` internal pipelines still accept an optional `org_id` parameter for backwards compatibility with the existing 240 AI unit/integration tests; backend callers pass `course_id` into that slot while all SQL queries filter strictly on `course_id` and `documents.status = 'ready'`.

## Known Blockers / External Prerequisites

- **PostgreSQL 16 + pgvector runtime:** No PostgreSQL container or cached `pgvector/pgvector:pg16` image was available in this environment, so live Alembic migration tests and the 10 DB-backed tests in `tests/test_schema.py` and `tests/test_{attempts,courses,documents,quizzes}.py` skip cleanly with `database not available` / `No migrated database`.
- **Production embeddings:** `01_schema.sql` enforces `vector(1536)`. Local Ollama uses `nomic-embed-text` (768d) and must not be mixed with or padded into 1536d production columns.
- **Small local model (`qwen2.5:1.5b`):** Previously documented live limitations remain (multi-MCQ `correct_index` shift, cloze `_____` omission / CPU timeouts on large batches, occasional language drift now caught by `validate_language_script()`).
- **Conversation summaries:** `tutor_conversations` in `01_schema.sql` has no `summary` column; summarization stays transient unless a future migration adds it.
