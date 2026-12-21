# Test Coverage Report

> **Honest measurement notice:** `pytest` and `pytest-cov`/`coverage.py` are **not installed** in `venv` (only `httpx`, `anyio`, `fastapi`, `sqlalchemy`, etc.). Therefore:
> - Line coverage below was measured directly using Python stdlib `trace.Trace` during `qa_isolated_suite.py` (which counts all non-empty, non-comment lines including docstrings, imports, and type declarations, and does not fully trace every async coroutine frame).
> - **Branch coverage** could not be accurately measured without `coverage.py` / `pytest-cov` and is reported as **Not Measured** rather than estimated.

## Summary

| Metric | Value |
|---|---|
| OpenAPI operations accounted for | **67 / 67 (100.0%)** |
| Live read-only GET operations verified on Supabase | **30 / 30 (100.0%)** |
| Isolated mocked write operations verified | **37 / 37 (100.0%)** |
| RBAC test pass rate | **100.0%** (0 failures) |
| Combined test pass rate (this run) | **189 / 189 (100.0%)** |
| Raw stdlib `trace` line hit rate (isolated suite only) | `1103 / 7033 (15.7%)` |
| Branch coverage | Not measured (`coverage.py` / `pytest-cov` not installed) |

## Per-File Line Coverage (stdlib `trace` on `qa_isolated_suite.py`)

| File | Hit Lines | Non-Blank/Non-Comment Lines | % |
|---|---|---|---|
| `app/__init__.py` | 0 | 0 | 100.0% |
| `app/api/analytics.py` | 0 | 43 | 0.0% |
| `app/api/assignments.py` | 7 | 113 | 6.2% |
| `app/api/attempts.py` | 4 | 63 | 6.3% |
| `app/api/course_documents.py` | 7 | 65 | 10.8% |
| `app/api/courses.py` | 10 | 127 | 7.9% |
| `app/api/documents.py` | 45 | 394 | 11.4% |
| `app/api/evaluation.py` | 2 | 68 | 2.9% |
| `app/api/jobs.py` | 0 | 16 | 0.0% |
| `app/api/quizzes.py` | 18 | 174 | 10.3% |
| `app/api/tutor.py` | 11 | 82 | 13.4% |
| `app/core/__init__.py` | 0 | 0 | 100.0% |
| `app/core/auth.py` | 9 | 83 | 10.8% |
| `app/core/config.py` | 0 | 22 | 0.0% |
| `app/core/errors.py` | 13 | 58 | 22.4% |
| `app/core/rbac.py` | 3 | 108 | 2.8% |
| `app/db/__init__.py` | 0 | 3 | 0.0% |
| `app/db/base.py` | 0 | 3 | 0.0% |
| `app/db/dependencies.py` | 0 | 6 | 0.0% |
| `app/db/session.py` | 0 | 15 | 0.0% |
| `app/db/test_db.py` | 0 | 14 | 0.0% |
| `app/main.py` | 3 | 81 | 3.7% |
| `app/models/assignment.py` | 0 | 91 | 0.0% |
| `app/models/attempt.py` | 0 | 54 | 0.0% |
| `app/models/document.py` | 0 | 111 | 0.0% |
| `app/models/evaluation.py` | 0 | 40 | 0.0% |
| `app/models/job.py` | 0 | 42 | 0.0% |
| `app/models/quiz.py` | 0 | 91 | 0.0% |
| `app/models/reference.py` | 0 | 59 | 0.0% |
| `app/models/tutor.py` | 0 | 44 | 0.0% |
| `app/models/usage.py` | 0 | 30 | 0.0% |
| `app/repositories/__init__.py` | 0 | 0 | 100.0% |
| `app/repositories/analytics_repository.py` | 0 | 165 | 0.0% |
| `app/repositories/assignment_repository.py` | 0 | 102 | 0.0% |
| `app/repositories/attempt_repository.py` | 0 | 78 | 0.0% |
| `app/repositories/course_repository.py` | 0 | 112 | 0.0% |
| `app/repositories/document_repository.py` | 0 | 66 | 0.0% |
| `app/repositories/evaluation_repository.py` | 0 | 61 | 0.0% |
| `app/repositories/job_repository.py` | 11 | 61 | 18.0% |
| `app/repositories/quiz_repository.py` | 0 | 73 | 0.0% |
| `app/repositories/tutor_repository.py` | 0 | 77 | 0.0% |
| `app/schemas/analytics.py` | 0 | 66 | 0.0% |
| `app/schemas/assignment.py` | 6 | 102 | 5.9% |
| `app/schemas/attempt.py` | 0 | 63 | 0.0% |
| `app/schemas/common.py` | 0 | 9 | 0.0% |
| `app/schemas/course.py` | 4 | 71 | 5.6% |
| `app/schemas/document.py` | 2 | 71 | 2.8% |
| `app/schemas/evaluation.py` | 3 | 46 | 6.5% |
| `app/schemas/job.py` | 0 | 20 | 0.0% |
| `app/schemas/quiz.py` | 11 | 116 | 9.5% |
| `app/schemas/tutor.py` | 2 | 39 | 5.1% |
| `app/services/ai_provider.py` | 178 | 286 | 62.2% |
| `app/services/analytics_service.py` | 0 | 192 | 0.0% |
| `app/services/assignment_service.py` | 151 | 389 | 38.8% |
| `app/services/attempt_service.py` | 134 | 288 | 46.5% |
| `app/services/chunking_service.py` | 0 | 58 | 0.0% |
| `app/services/course_document_service.py` | 79 | 228 | 34.6% |
| `app/services/course_service.py` | 59 | 269 | 21.9% |
| `app/services/document_content_service.py` | 0 | 25 | 0.0% |
| `app/services/document_processing_service.py` | 0 | 45 | 0.0% |
| `app/services/document_processor.py` | 0 | 84 | 0.0% |
| `app/services/document_status_service.py` | 0 | 61 | 0.0% |
| `app/services/evaluation_service.py` | 33 | 133 | 24.8% |
| `app/services/job_service.py` | 12 | 151 | 7.9% |
| `app/services/marking_service.py` | 8 | 33 | 24.2% |
| `app/services/quiz_service.py` | 182 | 423 | 43.0% |
| `app/services/storage_service.py` | 0 | 69 | 0.0% |
| `app/services/tutor_service.py` | 77 | 191 | 40.3% |
| `app/services/usage_service.py` | 19 | 51 | 37.3% |
| `app/workers/document_worker.py` | 0 | 102 | 0.0% |
| `app/workers/job_worker.py` | 0 | 457 | 0.0% |
