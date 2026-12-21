# Open issues across the project documents

Settle these at the daily check-in before coding against the affected contract.

| # | Issue | Where | Decide |
|---|---|---|---|
| 1 | `ai_jobs.type` CHECK lists 4 types; the Backend job table has a 5th, `evaluation` | Schema vs Backend, Jobs | B1 + B3 |
| 2 | `ai_jobs` has no `attempts` or `run_after` column, needed for 3 retries with growing delay | Schema vs Backend, Jobs | B3 asks B1 |
| 3 | `refresh_tokens` has no `org_id`; a multi-organisation user's refresh cannot restore the organisation | Schema vs Backend, /auth/refresh | B1 |
| 4 | `usage_events.kind` allows only embedding, quiz_generation, tutor, grading; assignment generation and judge calls would violate it | Schema vs Backend | B3 + B1 |
| 5 | Refresh token storage: HttpOnly cookie (Master) vs session storage (Frontend); the API takes it in the body | Master vs Frontend vs Backend | B1 + F1 |
| 6 | Rate limits: 60/min and 10 AI/min per user (Backend) vs per user and per organisation counters (AI Guide) vs per-user daily limit (Master) | Backend vs AI vs Master | B1 |
| 7 | POST and GET /evaluations are Admin only, but screen S-21 is for Admin and Trainer with a Run button | Backend vs Frontend | B3 + F2 |
| 8 | S-19 lets a Trainer pick a learner's progress; only GET /me/progress (Learner) exists | Backend vs Frontend | B3 + F3 |
| 9 | QuizGenerateRequest has topics, counts, difficulty; the S-10 form also selects documents | Backend vs Frontend | B2 + F2 |
| 10 | The `evaluation` job has no AI entry point in the AI Guide interface table | Backend vs AI | B3 + Q1 + AI |
| 11 | Late submit is a B2 edge case but `attempts` has no late column and quizzes have `due_at`; rule undefined | Backend vs Schema | B2 |
| 12 | `archived` status exists on quizzes and assignments but no endpoint sets it | Schema vs API | B2 + B3 |
| 13 | Assignments and submissions: Schema says B2 owns, Backend Guide says B3, AI grading is AI4 | Schema vs Backend | Project manager |

## Applied in migrations 0001 to 0007 (pending team confirmation)

The first migrations already apply these changes to the Database Schema so no merged migration has to be edited later.
If the team decides differently, change the migration before it is merged.

| # | Change in the code | Issue it settles |
|---|---|---|
| 1 | `ai_jobs.type` allows `evaluation` | Issue 1 |
| 2 | `ai_jobs.attempts` (default 0) and `ai_jobs.run_after` (default now) | Issue 2 |
| 3 | `refresh_tokens.org_id` NOT NULL, cascades with the organisation | Issue 3 |
| 4 | `usage_events.kind` allows `assignment_generation` and `evaluation` | Issue 4 |

## New decisions found while writing the models

| # | Decision | What was done | Decide |
|---|---|---|---|
| 14 | The Schema's column lists omit `created_at` on tables that its own indexes and rules need it for (`ai_jobs`, `usage_events`, `tutor_messages`) | Added `created_at` (default now) to invitations, courses, topics, documents, quizzes, assignments, tutor_conversations, tutor_messages, ai_jobs, eval_cases, evaluation_runs, usage_events | B1 |
| 15 | The Schema does not name the text-search configuration for `document_chunks.tsv` | Used `english`; AI2's keyword query must use the same configuration | B1 + AI2 |
| 16 | The Schema index `ai_jobs(org_id, status, created_at)` cannot serve the worker, which claims across organisations | Added partial index `ix_ai_jobs_queue (run_after, created_at) WHERE status = 'queued'`; the Schema requires a query plan with a new index, attach one in the pull request | B3 + B1 |
| 17 | Documents, topics, questions and similar rows have no Schema rule for deleting a topic | `documents.topic_id` and `questions.topic_id` are set to NULL on topic delete (documents already specified this) | B2 |
| 18 | Users are never deleted, so foreign keys to `users` have no cascade | Plain foreign keys; deleting a user fails by design (deactivate with `is_active = false`) | none |
