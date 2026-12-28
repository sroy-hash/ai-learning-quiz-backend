# AI Learning & Quiz Platform — Backend Repository

## Repository Purpose

This repository is an **infrastructure-ready DevOps starter codebase** for the **AI Learning & Quiz Platform** backend.

> **Responsibility Split:**
> - **DevOps:** Provides repository layout, Docker/Compose templates, environment templates, CI workflow foundation, and branching/onboarding guidelines.
> - **Backend Developers:** Responsible for implementing all application code—FastAPI endpoints, core configuration, SQLAlchemy/database models, Pydantic schemas, LangGraph/RAG services, background workers, and database migrations.

## Planned Technology Stack (Developer Implementation)

- **Language:** Python 3.12+
- **Web Framework:** FastAPI
- **Database & Vector Store:** PostgreSQL + `pgvector`
- **AI / Orchestration:** LangGraph + RAG pipelines
- **Containers:** Docker & Docker Compose
- **CI:** GitHub Actions

## Repository Structure

```text
ai-learning-quiz-backend/
├── .github/workflows/ci.yml   # CI foundation (hygiene active; app checks pending developer code)
├── app/
│   ├── api/                   # API route handlers (to be implemented by developers)
│   ├── core/                  # Settings, security, DB setup (to be implemented)
│   ├── models/                # Database models (to be implemented)
│   ├── schemas/               # Request/response schemas (to be implemented)
│   ├── services/              # LangGraph, RAG, domain services (to be implemented)
│   └── workers/               # Background job workers (to be implemented)
├── migrations/                # Database migration scripts (to be implemented)
├── scripts/                   # Operational & utility scripts
├── docs/                      # Architecture and developer documentation
├── Dockerfile                 # Multi-stage template (pending developer integration)
├── docker-compose.yml         # PostgreSQL + pgvector ready; API service pending app code
├── .env.example               # Base environment variable template
├── .env.dev.example           # DEV template (placeholders only)
├── .env.staging.example       # STAGING template (placeholders only)
├── .env.prod.example          # PROD/DEMO template (placeholders only)
├── .gitignore
├── .dockerignore
└── README.md
```

## Required Tools & Prerequisites

- **Git** (2.30+)
- **SSH access** configured for GitHub (`git@github.com`)
- **Python 3.12+**
- **Docker** & **Docker Compose** (v2)

## Environment Variable Configuration

Environment templates contain **safe placeholders only**—never commit `.env` files or secrets.

1. Copy the base template for local development:
   ```bash
   cp .env.example .env
   ```
2. Update `.env` with your local PostgreSQL credentials and any provider keys required once services are implemented.
3. Environment-specific templates are also available: `.env.dev.example`, `.env.staging.example`, and `.env.prod.example`.

## Docker Usage

The `db` service (`pgvector/pgvector:pg16`) can be started immediately for local database development:

```bash
docker compose up -d db
```

Stop services:

```bash
docker compose down
```

> **Note:** `Dockerfile` and the `api` service in `docker-compose.yml` are **templates pending developer integration**. Once developers add `requirements.txt` and `app/main.py`, uncomment the corresponding lines in `Dockerfile`, `docker-compose.yml`, and `.github/workflows/ci.yml`.

## Branching Strategy

- **`main`** — Stable integration branch. No direct feature commits.
- **`backend/feature-name`** — New backend features (e.g., `backend/rag-ingestion`).
- **`backend/bugfix-name`** — Backend bug fixes (e.g., `backend/fix-pgvector-index`).

*(Frontend branches follow `frontend/feature-name` and `frontend/bugfix-name` in the frontend repository.)*

## Git Workflow & Developer Onboarding

### 1. Clone the Repository (SSH)

```bash
git clone git@github.com:sroy-hash/ai-learning-quiz-backend.git
cd ai-learning-quiz-backend
```

### 2. Create a Feature or Bugfix Branch

```bash
git checkout main
git pull origin main
git checkout -b backend/your-feature-name
```

### 3. Commit Conventions

Use clear, descriptive commit messages (Conventional Commits recommended):

```bash
git status
git add <files>
git commit -m "feat(backend): add FastAPI entrypoint and health check"
```

Common prefixes: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `ci`.

### 4. Push Your Branch

```bash
git push -u origin backend/your-feature-name
```

### 5. Pull Request & Merge Workflow

1. Open a Pull Request on GitHub targeting `main` (e.g., `gh pr create --base main`).
2. Describe the changes, test steps, and any new environment variables added to `.env.example`.
3. Ensure all GitHub Actions CI checks pass.
4. Request peer review and merge via Pull Request (squash or merge commit per team agreement).
5. Delete the merged feature branch after merge.

---

## Added: feature code and B2 modules

Run locally (Python 3.12, PostgreSQL 16 with pgvector), from this folder:

```bash
rm -rf .venv && python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head          # migrations now live in migrations/
uvicorn app.main:app --reload # docs at http://localhost:8000/docs
pytest
```

Settings are read from `.env` (never commit it).

### B2 (implemented): courses, topics, enrolments, documents, quizzes, attempts

Choices made where the team guide is silent; confirm these at the check-in:

- Starting an attempt after `due_at` is refused. Submitting late or over the time limit is accepted and returned as `is_late`.
- A quiz cannot be unpublished once a learner has started it.
- Question order is shuffled per learner; option order is not.
- `GET /quizzes/{id}/export` returns CSV (stretch item).

Handoffs:

- AI team: `ingest` payload `{document_id}`. `quiz_generation` payload `{course_id, created_by, topic_ids, question_counts, difficulty}`,
  or `{quiz_id, question_id, hint}` to replace one question.
- AI team: search needs `async app.ai.retrieve(org_id, course_id, query, top_k, mode)`; until then it returns 502.
- B1: `/auth` routes are still empty. B3: `services/jobs.py` and the worker handlers are still stubs, so queued jobs do not run.
