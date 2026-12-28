# Meridian Learn — Full-Stack Integration Report

**Date:** 2026-12-28
**Integration Branches (both independent repositories):**
- Backend: `sroy-hash/ai-learning-quiz-backend` → `integration/full-stack` (branched directly from `origin/master` `7c5675b`)
- Frontend: `sroy-hash/ai-learning-quiz-frontend` → `integration/full-stack` (branched directly from `origin/master` `887c835`)

> Note: Both repositories use `master` as their default branch (both are pure DevOps templates with no app code). Neither `master` branch was modified or pushed.

---

## 1. Branch Audit

### Backend (`sroy-hash/ai-learning-quiz-backend`)

| Branch | Latest Commit | Features Discovered | Status |
|---|---|---|---|
| `origin/master` | `7c5675b` | Pure DevOps template (no app code) | Base of `integration/full-stack` |
| `origin/full-integration` | `0bcae02` | Unified backend + canonical `app/ai/` layer (all 4 AI branches, real worker SQL adapters, CORS, OpenAPI 65 ops, Ollama OOM/EOF resilience, short-ref quiz pipeline, `370 passed, 1 skipped`, 6/6 live PG E2E passing) | **Merged** into `integration/full-stack` |
| `origin/backend-krishna` | `5003445` (Dec 27, 2026) | **NEW:** `app/api/users.py`, `app/services/invitation_service.py`, `app/services/email_service.py`, `app/models/auth_tokens.py`, `app/core/rate_limit.py`, `app/repositories/organization_repository.py`, `migrations/001_add_users_organisation.sql` (adds `public.users.organisation -> organizations(id)`), and 13 new test files | **Not blindly merged** — uses an incompatible DB/repo layout (`app/db/dependencies.py`, `app/core/rbac.py`, `app/models/reference.py` without pgvector, placeholder `app/services/ai_provider.py`). Requires schema decision on `public.organizations` + `users.organisation` before porting endpoints. |
| `origin/backend-sudeep` | `4478ee9` | Upload validation, storage fallback, embedding dim check | Already selectively integrated into `full-integration` (`d8539ce`) |
| `origin/ai-integration` | `b3c7e1e` | Consolidated AI modules | Already merged into `full-integration` |
| `origin/ai`, `origin/ai-tarush`, `origin/ai-pranav`, `origin/ai-soujanya`, `origin/ai-mangal` | (ancestors) | Individual AI module branches | Already merged into `ai-integration` / `full-integration` |

### Frontend (`sroy-hash/ai-learning-quiz-frontend`)

| Branch | Latest Commit | Features Discovered | Status |
|---|---|---|---|
| `origin/master` | `887c835` | Pure DevOps template (no app code) | Base of `integration/full-stack` |
| `origin/integration/frontend-backend` | `dd076c6` (Dec 27, 2026) | Latest unified React 19 + Vite 8 + TypeScript 7 + Tailwind v4 SPA with all 4 roles, Super Admin console, landing/auth updates | **Merged** into `integration/full-stack` |
| `origin/integration/frontend` | `c865b5d` | Full Playwright test suite + merged feature branches | Ancestor of `dd076c6` (included) |
| `origin/feature/asathia` | `00377db` | Trainer dashboard & screens | Already merged |
| `origin/feature/ashikhar` | `068bfc5` | Foundation, auth, Admin dashboard | Already merged |
| `origin/feature/msahoo` | `85b2198` | Learner dashboard & screens | Already merged |

---

## 2. Git Integration

| Repository | Base Commit | Integration Branch | Merge Commit |
|---|---|---|---|
| `ai-learning-quiz-backend` | `7c5675b` (`origin/master`) | `integration/full-stack` | `6b6f8c8` |
| `ai-learning-quiz-frontend` | `887c835` (`origin/master`) | `integration/full-stack` | `ca6c4ec` |

Both repositories remain strictly separate with independent histories. No commits were pushed to `master`, and no force-pushes were performed.

---

## 3. Backend, Database & Supabase Status

- **Canonical backend:** FastAPI + Pydantic v2 + SQLAlchemy async + Alembic + real worker (`app/worker.py`, `app/services/job_handlers.py`), **65 OpenAPI operations** in `docs/openapi.json`.
- **Config compatibility:** `app/core/config.py` now accepts both `JWT_SECRET` and `JWT_SECRET_KEY` (via Pydantic `AliasChoices`).
- **Live Supabase PostgreSQL (read-only inspection completed, NO writes/migrations executed):**
  - Connected cleanly via `DATABASE_URL` pooler (`aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres`).
  - **26 public tables:** all 25 v2 application tables **plus `organizations`** (`id`, `name`, `slug`, `plan`, `created_at`).
  - **Actual org design on live Supabase:** `public.users.organisation` is `uuid NOT NULL` referencing `public.organizations(id)` (matches `origin/backend-krishna` `migrations/001_add_users_organisation.sql`). **No `org_id` column exists on any other domain table** (`courses`, `topics`, `documents`, `document_chunks`, `quizzes`, `questions`, `assignments`, `tutor_*`, `ai_jobs` all match v2 single-org schema).
  - **Vector columns:** `document_chunks.embedding` and `questions.embedding` are both **`vector(1536)`** (`pgvector 0.8.2`) — exact match to `EMBEDDING_DIM = 1536`.
  - **Alembic table:** `alembic_version` is not present on live Supabase — **do NOT run `alembic upgrade head` blindly**.
  - **Existing row counts (read-only):** `organizations=1`, `users=19`, `courses=3`, `topics=8`, `documents=6`, `document_chunks=12`, `quizzes=3`, `assignments=1`, `invitations=4`, `ai_jobs=6`.
  - **Supabase Storage REST check:** returned DNS resolution error inside `ai-dev` container (`diwhwbaringdxnzvmnqb.supabase.co` not resolvable from inside that container).
- **Local Docker stack (running & verified):** `ai-postgres-test` (`pgvector/pgvector:pg16`), `ai-ollama` (`gemma3:4b`, `qwen3-embedding:4b` 1536-dim), and `ai-dev` (`python:3.12-slim`).

---

## 4. Frontend Status

- **Stack:** React 19, Vite 8, TypeScript 7, Tailwind CSS v4, React Router v7.
- **Roles & routes preserved:** Super Admin (`/platform`, `/platform/usage`), Admin (`/settings/team`, `/analytics`), Trainer (`/courses/:id/material`, `topics`, `learners`, `quizzes`, `evaluation`), Learner (`/quizzes/:id/take`, `/attempts/:id`, `/courses/:id/tutor`, `/progress`).
- **New central API client added:** `src/services/apiClient.ts` (typed, configurable exclusively via `VITE_API_BASE_URL`, JWT access/refresh single-flight rotation, SSE tutor streaming parser, `pollJobUntilDone()`).
- **Environment config updated:** `.env.example` now uses `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1` (replacing legacy `NEXT_PUBLIC_*` variables), plus `src/vite-env.d.ts`.
- **Remaining mock data:** Existing UI pages (`AuthContext`, `AppDataContext`, `src/data/mock/*`) still run in local demo/mock mode and have not yet been switched over page-by-page to `apiClient`. This preserves 100% of existing UI and avoids fabricating backend responses for endpoints missing from `integration/full-stack` (such as `/organizations`, `/users`, `/invitations`, and open `/auth/signup`).

---

## 5. AI Status

- **Shared LLM layer (`app/ai/llm/`):** Azure OpenAI, OpenAI, Anthropic, Ollama (with bounded transient 5xx/EOF retry and optional `OLLAMA_NUM_CTX` / `OLLAMA_KEEP_ALIVE` / `OLLAMA_EMBED_KEEP_ALIVE`).
- **Ingestion, Embeddings & pgvector Retrieval:** Verified live against `ai_learning_live` (`status=ready`, 1536-dim vectors, pgvector hit score `0.6363`).
- **Quiz Generation & Repair:** Short source/topic refs (`S1..SN`, `T1..TN`), exact per-batch counts, request-scoped verdict & embedding caches, duplicate-repair chunk rotation, local judge batch indices (`1..N`). Stage A (6Q) passed live; Stage B (15Q) and Stage C (30Q) live runs remain pending.
- **Tutor (SSE + Grounding + Citations):** Verified live against `ai_learning_live` (grounded `def`, follow-up `return`, exact refusal on Mars).
- **Assignments & Evaluation:** Verified live against `ai_learning_live` (relevant `7.00/7.00` vs irrelevant `0.00/7.00`; evaluation `error_count == 0`).

---

## 6. Automated Verification Results

| Check | Repository | Expected | Actual | Status |
|---|---|---|---|---|
| `python -m compileall -q app` | Backend | Exit 0 | Exit 0 | **PASS** |
| `python -m pip check` | Backend | No broken reqs | `No broken requirements found.` | **PASS** |
| `pytest tests/ -q -rs` (`ai_learning_test`) | Backend | All pass | **`370 passed, 1 skipped in 13.60s`** (opt-in `tests/tutor/test_llm_connection.py:90`) | **PASS** |
| `npm ci` (`node:22-alpine`) | Frontend | Clean install | `added 62 packages, found 0 vulnerabilities` | **PASS** |
| `npm run typecheck` (`tsc --noEmit`) | Frontend | 0 TS errors | Exit 0, 0 errors | **PASS** |
| `npm run build` (`vite build`) | Frontend | Clean bundle | `1757 modules transformed`, built in `1.46s` | **PASS** |
| Live local Docker PG + Ollama E2E (`0bcae02`) | Backend + AI | 6/6 workflows | `ingestion`, `quiz`, `attempt`, `assignment` (`7.00` vs `0.00`), `tutor`, `evaluation` passed | **PASS** (prior run) |
| Live Supabase PostgreSQL (read-only) | Backend | Connected | Connected via pooler; 26 tables (`organizations` + `users.organisation uuid NOT NULL`), `vector(1536)`, `pgvector 0.8.2`, NO writes/migrations | **PASS** (read-only) |
| Live Supabase Storage REST API | Backend | List buckets | Container DNS error resolving `*.supabase.co` | **BLOCKED** |

---

## 7. Remaining Work & Blockers

1. **Align `User.organisation` + `Organization` ORM model** — live Supabase has `public.organizations` (1 row) and `public.users.organisation uuid NOT NULL`. Add `Organization` + `User.organisation` (and `users.py` / `invitation_service.py` from `origin/backend-krishna` `5003445`) before running user-creation (`accept-invite`) writes against live Supabase.
2. **Supabase Storage DNS/network** — verify `SUPABASE_URL` bucket listing from a host/container with DNS access to `*.supabase.co`.
3. **Frontend team handoff** — push local frontend `integration/full-stack` (`bd2fea5`) once `Scorpy30` has write access on `sroy-hash/ai-learning-quiz-frontend` (or let frontend team pull `apiClient.ts`), then wire remaining mock contexts to `apiClient`.
4. **Live 15Q & 30Q quiz benchmarks** — pending re-run after duplicate-repair fix (`avoid_cited=True` + repair temperature).
5. **Security note:** Rotate the Supabase service-role key and DB password after local testing if they were shared in chat history.

---

## 8. How to Run Locally

### Backend + Worker + Local AI (Docker)
```bash
docker start ai-postgres-test ai-ollama ai-dev
# API
docker exec -d -e JWT_SECRET=<32+chars> -e DATABASE_URL=postgresql+asyncpg://ai_test:ai_test_local@ai-postgres-test:5432/ai_learning_test -e CORS_ORIGINS=http://localhost:5173,http://localhost:3000 ai-dev uvicorn app.main:app --host 0.0.0.0 --port 8000
# Worker
docker exec -d -e JWT_SECRET=<32+chars> -e DATABASE_URL=postgresql+asyncpg://ai_test:ai_test_local@ai-postgres-test:5432/ai_learning_test ai-dev python -m app.worker
```

### Frontend (Node 22 Docker — since Node is not installed on host PATH)
```bash
docker run --rm -it -p 5173:5173 -v /Users/tbkumar/ai-learning-quiz-frontend:/app -w /app node:22-alpine sh -c "npm run dev -- --host 0.0.0.0"
```

---

## 9. How Teammates Obtain the Integrated Code

```bash
# Backend
git fetch origin && git switch integration/full-stack

# Frontend
git fetch origin && git switch integration/full-stack
```

---

## 10. Production Deployment Order

1. Confirm live Supabase schema & apply reviewed migrations (`users.organisation` / pgvector `1536`).
2. Deploy backend independently with server-side secrets (`DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET`, `CORS_ORIGINS`, AI provider keys).
3. Verify `GET /api/v1/health` and `/openapi.json`.
4. Configure frontend `VITE_API_BASE_URL=https://<BACKEND-DOMAIN>/api/v1` (no backend secrets).
5. Deploy frontend independently and verify real browser-to-backend login across all four roles.
