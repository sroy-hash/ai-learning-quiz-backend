# Migration plan (B1 writes every migration; one migration per pull request)

Status: migrations 0001 to 0007 are written, apply and roll back cleanly on PostgreSQL 16 with pgvector 0.6, and
`alembic check` reports no difference from the models.

Order follows foreign keys. 22 tables in total.

| Rev | Name | Tables and indexes | Needed by |
|---|---|---|---|
| 0001 | accounts | `CREATE EXTENSION IF NOT EXISTS vector`; organizations, users, memberships, invitations, refresh_tokens; index memberships(user_id) | B1 day 1-2 |
| 0002 | jobs_usage | ai_jobs, usage_events; indexes ai_jobs(org_id, status, created_at), usage_events(org_id, created_at) | B3 day 1-2 |
| 0003 | content | courses, topics, enrollments, documents, document_chunks; indexes courses(org_id), documents(org_id, course_id, status), GIN on chunks.tsv, HNSW on chunks.embedding (cosine), chunks(org_id, course_id). Also reviewed by AI1 | B2 day 3 |
| 0004 | quizzes | quizzes, questions, attempts, attempt_answers; indexes quizzes(org_id, course_id, status), questions(quiz_id, position), attempts(user_id) and (quiz_id), attempt_answers(question_id) | B2 day 6 |
| 0005 | assignments | assignments, submissions | B3 day 6-8 |
| 0006 | tutor | tutor_conversations, tutor_messages; index tutor_messages(conversation_id, created_at) | B3 day 3-5 (stub answers) |
| 0007 | evaluation | eval_cases, evaluation_runs (both reference courses, so they cannot come earlier) | B3 day 11-13 |

Why this order differs from the Backend Guide: its schedule gives B1 only the account tables on days 1-2, but B3 needs
`ai_jobs` on days 1-2 and B2 needs the content tables on day 3. 0002 and 0003 close that gap. 0006 moves before
day 3-5 because the tutor conversation endpoints with a stub answer need those tables.

These four are already folded into the migrations (see docs/open_issues.md). Original instruction: fold these into the first migration of the affected table before it is merged (editing a merged migration is forbidden;
see docs/open_issues.md for the full list): #1 add `evaluation` to ai_jobs.type, #2 add attempts and run_after to
ai_jobs, #3 add org_id to refresh_tokens, #4 extend usage_events.kind.
