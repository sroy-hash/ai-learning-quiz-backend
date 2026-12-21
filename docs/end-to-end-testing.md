# End-to-End Testing Summary

## Commands (run inside `ai-dev`)

```bash
docker exec -e JWT_SECRET=test-secret-of-at-least-32-characters-long ai-dev python -m compileall -q app
docker exec -e JWT_SECRET=test-secret-of-at-least-32-characters-long ai-dev python -m pip check
docker exec -e JWT_SECRET=test-secret-of-at-least-32-characters-long ai-dev python -m pytest tests/ -q -rs
```

## Coverage Categories

- **Deterministic AI layer tests (`tests/ai/`, `tests/tutor/`):** Ingestion, retrieval (keyword/semantic/hybrid/RRF/topic adapter), quiz generation & repair & balance, assignment generation & grading guardrails, tutor pipeline & mandatory grounding & SSE event order, guardrails, evaluation dataset & RAGAS runner, and MCP server discovery/invocation.
- **Deterministic backend integration tests (`tests/test_schema.py`, `tests/test_app.py`, `tests/test_auth_schemas.py`, `tests/test_full_integration_backend.py`):** 25-table v2 metadata parity, zero `org_id` columns, 1536d vector dimensions, normalized junction tables, OpenAPI route surface, single-org JWT + 4-role RBAC, `usage_events.kind` mapping, unified `ai_jobs` dispatcher, and MCP backend adapter importability.
- **DB-backed tests (auto-skipped when PostgreSQL is unreachable):** 4 tests in `tests/test_schema.py` and 6 API lifecycle tests in `tests/test_{attempts,courses,documents,quizzes}.py` using `tests/b2_helpers.py`.
- **Opt-in live model test (auto-skipped without `RUN_REAL_LLM_TESTS=1`):** `tests/tutor/test_llm_connection.py:90`.

To execute the skipped DB-backed tests in CI or locally, start PostgreSQL 16 with `pgvector`, set `DATABASE_URL`, run `alembic upgrade head`, and re-run `pytest tests/ -q -rs`.
