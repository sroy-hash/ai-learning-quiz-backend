# Database Compatibility (`01_schema.sql` v2 — Single Organisation)

Authoritative source: `docs/project-reference/01_schema.sql` (PostgreSQL 16 + `pgvector`).
ORM models: `app/models/{base,accounts,content,quizzes,assignments,tutor,platform}.py`.
Baseline migration: `migrations/versions/0001_v2_single_org_schema.py`.

## Key Architectural Alignment

- **Single organisation (Nisum):** `organizations` and `memberships` tables are removed; no table carries `org_id`.
- **4-role hierarchy on `users.role`:** `super_admin`, `admin`, `trainer`, `learner`. `protect_last_super_admin()` trigger is preserved in the baseline migration.
- **Tenant & data isolation:** Every course-scoped resource filters by `course_id`, ownership (`user_id` / `created_by`), enrollment (`enrollments`), and `documents.status = 'ready'`.
- **Normalized tables in v2:**
  - `question_sources(question_id, chunk_id)` replaces `questions.source_chunk_ids`.
  - `assignment_criteria(id, assignment_id, position, name, description, max_marks)` and `submission_scores(submission_id, assignment_id, criterion_id, ai_score, ai_justification, final_score, comment)` replace `marking_guide jsonb`.
  - `tutor_message_citations(message_id, rank, chunk_id, snippet)` replaces `tutor_messages.citations jsonb`.
  - `tutor_messages` includes `grounded`, `guardrail_flags`, `input_tokens`, `output_tokens`.
  - `eval_cases`, `evaluation_runs`, and `evaluation_results` match v2 naming.
- **Document deduplication:** `documents` enforces `UNIQUE (course_id, content_hash)` and `CHECK (status <> 'failed' OR error_message IS NOT NULL)`.
- **Vector columns:** `document_chunks.embedding` and `questions.embedding` are strictly `vector(1536)`.
- **Usage events:** `usage_events.kind` permits exactly 7 values: `embedding`, `rerank`, `quiz_generation`, `assignment_generation`, `grading`, `tutor`, `evaluation`.
- **Refresh tokens:** `refresh_tokens` uses `family_id` and `replaced_by` for rotation tracking (no `org_id`).
- **Invitations:** `invitations` tracks `accepted_user_id` and restricts role to `('admin', 'trainer', 'learner')`.

## Verification Status

- SQLAlchemy metadata matches all 25 tables, zero `org_id` columns, 1536d vector columns, and normalized junction tables — verified in `tests/test_schema.py`.
- Alembic baseline migration `migrations/versions/0001_v2_single_org_schema.py` uses a PostgreSQL-aware statement splitter (`split_pg_statements()`) handling `--` comments, nested `/* ... */` comments, single/double quotes, and `$tag$...$tag$` dollar-quoted blocks.
- Verified on isolated `ai-postgres-test` (`pgvector/pgvector:pg16`, database `ai_learning_test`):
  - `alembic upgrade head` → `alembic downgrade base` → `alembic upgrade head` all passed cleanly.
  - All 25 application tables (+ `alembic_version`), `vector` 1.0.0 extension, `set_updated_at` and `protect_last_super_admin` functions, and RLS enabled on all 26 public tables.
  - Real PostgreSQL bugs caught and fixed: `JSONB(none_as_null=True)` on `Question.options` / `Question.accepted_answers` (to satisfy `questions_shape`), and fetching `submitted_at` before mutating `attempt.status = "submitted"` (to avoid autoflush violating `attempts_submitted_complete`).
