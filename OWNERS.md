# Backend ownership map

Layers: router (`app/api`) -> service (`app/services`) -> repository (`app/repositories`) -> models (`app/models`).
A router never talks to the database. One module = one file per layer, so each person edits only their own files.

## Modules

| Module | Owner | Files | Endpoints |
|---|---|---|---|
| auth | B1 | `app/api/auth.py`, `services/auth.py`, `repositories/auth.py`, `schemas/auth.py`, `tests/test_auth.py` | 6 |
| orgs | B1 | `app/api/orgs.py`, `services/orgs.py`, `repositories/orgs.py`, `schemas/orgs.py`, `tests/test_orgs.py` | 8 |
| courses | B2 | `app/api/courses.py`, `services/courses.py`, `repositories/courses.py`, `schemas/courses.py`, `tests/test_courses.py` | 12 |
| documents | B2 | `app/api/documents.py`, `services/documents.py`, `repositories/documents.py`, `schemas/documents.py`, `tests/test_documents.py` | 7 |
| quizzes | B2 | `app/api/quizzes.py`, `services/quizzes.py`, `repositories/quizzes.py`, `schemas/quizzes.py`, `tests/test_quizzes.py` | 12 |
| attempts | B2 | `app/api/attempts.py`, `services/attempts.py`, `repositories/attempts.py`, `schemas/attempts.py`, `tests/test_attempts.py` | 6 |
| assignments | B3 | `app/api/assignments.py`, `services/assignments.py`, `repositories/assignments.py`, `schemas/assignments.py`, `tests/test_assignments.py` | 8 |
| tutor | B3 | `app/api/tutor.py`, `services/tutor.py`, `repositories/tutor.py`, `schemas/tutor.py`, `tests/test_tutor.py` | 5 |
| jobs | B3 | `app/api/jobs.py`, `services/jobs.py`, `repositories/jobs.py`, `schemas/jobs.py`, `tests/test_jobs.py` | 1 |
| analytics | B3 | `app/api/analytics.py`, `services/analytics.py`, `repositories/analytics.py`, `schemas/analytics.py`, `tests/test_analytics.py` | 4 |
| evaluation | B3 | `app/api/evaluation.py`, `services/evaluation.py`, `repositories/evaluation.py`, `schemas/evaluation.py`, `tests/test_evaluation.py` | 4 |

## Models

| File | Model owner | Tables |
|---|---|---|
| `app/models/accounts.py` | B1 | organizations, users, memberships, invitations, refresh_tokens |
| `app/models/content.py` | B2 | courses, topics, enrollments, documents, document_chunks (AI1 writes chunks) |
| `app/models/quizzes.py` | B2 | quizzes, questions, attempts, attempt_answers |
| `app/models/assignments.py` | B3 | assignments, submissions |
| `app/models/tutor.py` | B3 | tutor_conversations, tutor_messages |
| `app/models/platform.py` | B3 | ai_jobs, eval_cases, evaluation_runs, usage_events |

## Shared files

| Path | Owner | Notes |
|---|---|---|
| `app/core/*`, `app/api/health.py`, `app/api/router.py`, `app/main.py`, `app/schemas/common.py` | B1 | Others request changes at the daily check-in |
| `alembic/versions/*` | B1 | One migration per pull request; others ask B1 for new tables or columns |
| `app/worker.py` | B3 | Entry point `python -m app.worker` |
| `app/ai/*` | AI team | Backend imports entry points only; never edit |

## Rules

| Rule | Detail |
|---|---|
| Tenancy | org_id from the token only; repositories require org_id; other-organisation records return 404 |
| Errors | Raise classes from `app/core/errors.py`; the shape is `{"error": {"code","message","details"}}` |
| Contract change | Announce at the daily check-in, update the Backend Team Guide, then merge code |

## Additional shared files

| Path | Owner | Purpose |
|---|---|---|
| `app/core/logging.py` | B1 | Structured JSON logging with a request id on every line; no passwords, tokens or message text in logs. |
| `app/core/rate_limit.py` | B1, days 6-8 | Rate limiter: 60 requests/min per user, 10 AI requests/min per user, 429 with retry time. |
| `app/repositories/chunks.py` | B2 with AI1 and AI2 | Chunk queries for the AI team (insert, delete by document, keyword and vector search inputs); every function takes org_id and course_id. |
| `app/repositories/usage.py` | B3 | usage_events writes (model, tokens, cost) used by the AI llm module, and monthly aggregates for /analytics/usage. |
| `app/services/storage.py` | B2 | Upload storage under UPLOAD_DIR: server-side type and size checks (25 MB, PDF/DOCX/TXT/MD), generated file names, never the user's file name. |
| `app/services/job_handlers.py` | B3 with AI1 | Maps job types (ingest, quiz_generation, assignment_generation, grading, evaluation) to the AI team's entry points in app.ai. |
| `scripts/export_openapi.py` | B1 | Regenerates the OpenAPI file on every merge to main |
| `docs/migration_plan.md` | B1 | Migration order and the fixes to fold in before merging |
| `docs/work_plan.md` | all | Day-by-day plan per role |

## Outside `backend/` (other squads; shown for orientation, not created here)

| Path | Owner |
|---|---|
| `frontend/` | F1, F2, F3 |
| `mcp_server/` (Stretch), `eval/`, `seed/` | AI4, Q1, Q1 (each backend owner adds the seed rows their features need) |
| `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, Dockerfiles | Q1 |
