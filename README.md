# Meridian Learn: AI Learning & Quiz Platform

Trainers upload course material. The platform turns it into quizzes and assignments, answers learners'
questions from that material, and suggests marks that a trainer confirms.

| Part | Where | Built with |
|---|---|---|
| API and AI worker | `app/` | Python 3.12, FastAPI, SQLAlchemy, LangGraph |
| Database | `migrations/` | PostgreSQL 16 with pgvector |
| Website | `frontend/` | React 19, TypeScript, Vite, Tailwind CSS |

API requests, AI jobs and the website are described in `docs/openapi.json`, or at `/docs` on a running API.

## Run it with Docker

```bash
cp .env.example .env      # set POSTGRES_PASSWORD, JWT_SECRET and the AI provider
docker compose up --build
```

Website: http://localhost:3000. API: http://localhost:8000/docs.

## Run it for development

You need Python 3.12, Node.js 22, and PostgreSQL 16 with pgvector (`docker compose up -d db`).

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env                 # set DATABASE_URL, JWT_SECRET and the AI provider
alembic upgrade head
uvicorn app.main:app --reload        # terminal 1: API on port 8000
python -m app.worker                 # terminal 2: AI jobs. Without it nothing is generated or graded
cd frontend && npm ci && npm run dev # terminal 3: website on port 5173
```

Use a local database. Never point tests or `--reset` commands at a shared one.

The website uses the API by default. `VITE_DATA_MODE=demo` in `frontend/.env` switches it to sample data kept
in the browser, for design work without a backend. It never changes to sample data by itself.

### AI provider

`LLM_PROVIDER` is `azure_openai`, `openai`, `anthropic` or `ollama`; `.env.example` lists the settings of each.
Ollama runs on your own computer and is free, but slow. A hosted provider answers in seconds. To make Ollama faster:

- **Run the Ollama app directly, not in Docker.** On the team's Mac this wrote 2 to 3 times faster and read
  prompts 3 to 6 times faster, because Docker gets only some of the processor cores.
- **Set `OLLAMA_MAX_LOADED_MODELS=2`** where Ollama runs. The chat and embedding models then both stay in memory.
  With 1, every tutor question swaps them, which costs 20 to 140 seconds.
- **Leave it enough memory.** The two models need about 6 GB. If the computer starts swapping, everything stalls.
- Keep the computer awake while a job runs (`caffeinate -i` on a Mac).
`LLM_PRICES` must be set for the usage page to show cost; without it, cost is shown as 0.

### Email (optional)

Invitations and password resets are emailed when this is set up; otherwise the admin gets a link to pass on.

- **Gmail or another mail server:** set the `SMTP_*` values. Gmail needs 2-step verification and an
  [App Password](https://myaccount.google.com/apppasswords), not the normal password. If port 587 is blocked, 465
  is tried automatically.
- **Networks that block email (many company networks and VPNs):** open a free Brevo account, verify your sender
  address there, then set `EMAIL_API_KEY` and `SMTP_FROM_EMAIL`. This uses normal HTTPS. Resend works too with
  `EMAIL_API_PROVIDER=resend`, but needs your own domain.

`python -m scripts.email_check you@example.com` sends a test email and says what is wrong if it fails.

## Demo data

```bash
python -m scripts.demo_data --reset
```

This deletes and recreates only the database `ai_learning_demo`: six accounts, one course with material,
a quiz with attempts, a graded assignment and 30 evaluation questions. It refuses any server that is not local.
The AI provider must be running, because the material is really processed.

To show the demo, start the API and the worker with that database:

```bash
export DATABASE_URL="$(python -m scripts.demo_data --print-url)"
```

Accounts: `superadmin@example.com`, `admin@example.com`, `trainer@example.com`, `learner1@example.com` to `learner3@example.com`.
The password of all six is `Demo-Password-1`. Run the reset again before every demo.

Before a demo: run the reset, start everything, run `scripts/run_journey.sh` once, and open the course as
trainer and learner. Keep a recording of the full demo as a backup.

The course notes in `seed/material/` were written for this repository. Replace them, and the questions in
`seed/demo.json`, when the real Week 3 transcripts are available.

## Tests and checks

| Command | What it checks |
|---|---|
| `pytest` | API, database rules and AI code. Needs a local, empty test database in `DATABASE_URL` |
| `cd frontend && npx playwright test` | Website screens with sample data |
| `scripts/run_journey.sh` | Website, API, worker and database together, with a stand-in for the AI model (14 browser tests, about 90 seconds) |
| `scripts/run_journey.sh real` | The same with the AI provider from `.env` |
| `python -m scripts.load_check URL` | 20 learners at once; 95% of requests must finish within 300 ms. Demo data only |
| `python -m scripts.tutor_check URL` | 10 prepared tutor questions with sources, 5 it must refuse. Demo data and real AI |
| `python -m scripts.grading_check` | Whether the AI gives the same marks when it grades the same work again |

GitHub runs the first three on every push, plus lint, a scan for committed passwords and both Docker images.
Type checking (`mypy app`) is reported but does not block, because older code still has type errors.

`scripts/failed_jobs.sql` lists failed and stuck AI jobs with their error.

If the tutor finds nothing in a course whose chunks were inserted by hand, or after the embedding model changed, run
`python -m scripts.reembed_chunks COURSE_ID` to look, and again with `--apply` to create the embeddings again.

## MCP server

Lets a desktop AI client search the course material, list quizzes and write practice questions, with the
rights of one account:

```bash
MCP_USER_EMAIL=... MCP_USER_PASSWORD=... python -m scripts.mcp_server
```

## Known limits

- **One organisation.** The database has no separation between organisations.
- **One API process.** Request limits are counted in memory. With several API processes, each one counts for
  itself, so the real limit is higher. Move the counter in `app/core/rate_limit.py` to a shared store first.
- **AI quality scores** follow the RAGAS definitions but are calculated by the configured judge model, not by the
  RAGAS package.

## Working on the code

Branch from the integration branch, open a pull request, and wait for the checks to pass. Never commit `.env`
files. Who owns which part is in `OWNERS.md`; open questions between teams are in `docs/open_issues.md`.
