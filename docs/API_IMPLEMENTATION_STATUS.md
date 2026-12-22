# API Implementation Status

Source of truth: actual codebase + [openapi.json](openapi.json) (**75** registered operations).

## Summary by Module

| Module | Operations | Status | Notes |
|---|---|---|---|
| **General** (`/`, `/health`) | 2 | Completed & verified | DB connectivity checked on `/health`. |
| **Auth & Roles** | 3 | Completed & verified | `signup`, `login`, `PATCH /users/{id}/role`. |
| **Organizations** | 5 | Completed & verified | `super_admin` only; standalone table. |
| **Courses, Topics & Enrolments** | 12 | Completed & verified | Full CRUD + pagination + course scoping. |
| **Documents** (course + legacy) | 10 | Completed & verified | Upload, extract, chunk, status, retry (queues `ingest`), delete, chunks, search. |
| **Quizzes & Questions** | 13 | Completed & verified | CRUD, publish/unpublish, CSV/JSON export; `generate`/`regenerate` use DB-grounded AI adapter. |
| **Attempts & Auto-Marking** | 6 | Completed & verified | Shuffled order, hidden answers, server-side MCQ & `fill_blank` marking. |
| **Assignments & Submissions** | 9 | Completed & verified | CRUD, publish, `model_answer` protected, submission + `grading` job, trainer override. |
| **Tutor Conversations** | 5 | Completed & verified | CRUD + SSE streaming (`token`, `citations`, `done`) using DB-grounded adapter. |
| **Background Jobs** | 1 | Completed & verified | `GET /jobs/{job_id}`; `job_worker.py` handles all 5 job types. |
| **Analytics & Usage** | 4 | Completed & verified | Quiz stats, weak topics, `/me/progress`, `/analytics/usage`. |
| **Evaluation** | 5 | Completed & verified | Eval cases + runs + results using DB-grounded adapter. |

## Pending / Not Implemented (Not Registered in OpenAPI)
- `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`, `POST /api/v1/auth/accept-invite`
- `GET /api/v1/users`, `DELETE /api/v1/users/{user_id}`
- `POST /api/v1/invitations`, `GET /api/v1/invitations`, `DELETE /api/v1/invitations/{id}`
- Rate limiting (60 req/min general, 10 req/min AI)
- Multi-tenant `org_id` scoping on domain tables
- External LLM / LangGraph / RAGAS / `pgvector` embeddings (currently deterministic DB-grounded adapters in `app/services/ai_provider.py`).
