# AI Learning & Quiz Platform — Backend

## Project Overview

Backend service foundation for the AI Learning & Quiz Platform. Provides a FastAPI application with OpenAPI documentation, environment-based configuration, PostgreSQL + `pgvector` database setup, Alembic migrations, and a background worker entry point.

## Technology Stack

- **Language:** Python 3.12
- **Framework:** FastAPI + Uvicorn
- **Database:** PostgreSQL 16 + `pgvector`
- **ORM / Migrations:** SQLAlchemy 2.0 + Alembic + `psycopg`
- **Config / Validation:** Pydantic v2 + `pydantic-settings`
- **Containers:** Docker (multi-stage non-root image) + Docker Compose
- **CI:** GitHub Actions (Ruff, Mypy, import validation, Docker build)

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Environment Setup

Configuration templates are provided for each environment (safe placeholders only—never commit `.env` files):

- `.env.example` — Base local template
- `.env.dev.example` — `DEV` environment template
- `.env.staging.example` — `STAGING` environment template
- `.env.prod.example` — `PROD/DEMO` environment template

Copy `.env.example` to `.env` and fill in your local values:

```bash
cp .env.example .env
```

## Docker Commands

Start PostgreSQL (`pgvector`) and the backend API:

```bash
docker compose up --build -d
```

Stop containers:

```bash
docker compose down
```

Build the production Docker image directly:

```bash
docker build -t ai-learning-quiz-backend:latest .
docker run --rm -p 8000:8000 --env-file .env ai-learning-quiz-backend:latest
```

## Application Startup

Run database migrations:

```bash
alembic upgrade head
```

Start the FastAPI server (listens on `0.0.0.0:8000`):

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Verify endpoints:

- Health check: `GET http://localhost:8000/health` (and `/api/v1/health`)
- Swagger / OpenAPI docs: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

Start the background worker entry point:

```bash
python -m app.workers.main
```

## Git Workflow & Collaboration

### Clone Repository (SSH)

```bash
git clone git@github.com:sroy-hash/ai-learning-quiz-backend.git
cd ai-learning-quiz-backend
```

### Branch Conventions

- `main` — Default protected branch
- `backend/feature-name` — New backend features
- `backend/bugfix-name` — Backend bug fixes

Create a new feature or bugfix branch from `main`:

```bash
git checkout main
git pull origin main
git checkout -b backend/feature-name
```

### Commit and Push

```bash
git status
git add <files>
git commit -m "feat(backend): describe your change"
git push -u origin backend/feature-name
```

### Pull Request Instructions

1. Push your `backend/*` branch to GitHub.
2. Open a Pull Request targeting `main` on GitHub (or via `gh pr create --base main`).
3. Ensure the **Backend CI** workflow passes (lint, type check, import validation, Docker build).
4. Request review and merge via PR—do not commit or push directly to `main`.

### Recommended Branch Protection (`main`)

Configure on GitHub (`Settings -> Branches -> Branch protection rules`):

- Require a pull request before merging (at least 1 approval).
- Require status checks to pass before merging (`Lint, Type Check, and Import Validation`, `Build Docker Image`).
- Require branches to be up to date before merging.
- Disallow force pushes and branch deletions.
