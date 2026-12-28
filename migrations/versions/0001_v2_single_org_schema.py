"""Baseline single-organisation schema v2 (aligned 1:1 with ``01_schema.sql``).

Revision ID: 0001_v2_single_org_schema
Revises:
Create Date: 2026-12-21
"""

import re

from alembic import op

revision = "0001_v2_single_org_schema"
down_revision = None
branch_labels = None
depends_on = None

_DOLLAR_TAG_RE = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")


def split_pg_statements(sql: str) -> list[str]:
    """Split a PostgreSQL script into individual executable statements.

    Handles line comments (``--``), nested block comments (``/* ... */``),
    single-quoted literals (with ``''`` escapes), double-quoted identifiers
    (with ``""`` escapes), and dollar-quoted blocks (``$$ ... $$`` or
    ``$tag$ ... $tag$``) so internal semicolons inside PL/pgSQL functions and
    ``DO $$`` blocks are never split prematurely.
    """
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    in_line_comment = False
    block_comment_depth = 0
    dollar_tag: str | None = None

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        if in_line_comment:
            buf.append(ch)
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue

        if block_comment_depth > 0:
            if ch == "/" and nxt == "*":
                block_comment_depth += 1
                buf.append("/*")
                i += 2
                continue
            if ch == "*" and nxt == "/":
                block_comment_depth -= 1
                buf.append("*/")
                i += 2
                continue
            buf.append(ch)
            i += 1
            continue

        if dollar_tag is not None:
            if sql.startswith(dollar_tag, i):
                buf.append(dollar_tag)
                i += len(dollar_tag)
                dollar_tag = None
                continue
            buf.append(ch)
            i += 1
            continue

        if in_single:
            buf.append(ch)
            if ch == "'":
                if nxt == "'":
                    buf.append("'")
                    i += 2
                    continue
                in_single = False
            i += 1
            continue

        if in_double:
            buf.append(ch)
            if ch == '"':
                if nxt == '"':
                    buf.append('"')
                    i += 2
                    continue
                in_double = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            in_line_comment = True
            buf.append("--")
            i += 2
            continue

        if ch == "/" and nxt == "*":
            block_comment_depth = 1
            buf.append("/*")
            i += 2
            continue

        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue

        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue

        if ch == "$":
            match = _DOLLAR_TAG_RE.match(sql, i)
            if match is not None:
                dollar_tag = match.group(0)
                buf.append(dollar_tag)
                i = match.end()
                continue

        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf.clear()
            i += 1
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements

# Canonical SQL schema embedded verbatim so migrations never depend on docs/ files at runtime.
SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END $$;

CREATE TABLE users (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email          text        NOT NULL,
  password_hash  text        NOT NULL,
  full_name      text        NOT NULL CHECK (length(btrim(full_name)) > 0),
  role           text        NOT NULL DEFAULT 'learner'
                             CHECK (role IN ('super_admin','admin','trainer','learner')),
  is_active      boolean     NOT NULL DEFAULT true,
  last_login_at  timestamptz,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT users_email_lowercase CHECK (email = lower(btrim(email))),
  CONSTRAINT users_email_format    CHECK (email ~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$')
);
CREATE UNIQUE INDEX users_email_key ON users (email);
CREATE INDEX users_role_idx ON users (role) WHERE is_active;

CREATE TABLE invitations (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email            text        NOT NULL CHECK (email = lower(btrim(email))),
  role             text        NOT NULL CHECK (role IN ('admin','trainer','learner')),
  token_hash       text        NOT NULL UNIQUE,
  invited_by       uuid        REFERENCES users(id) ON DELETE SET NULL,
  expires_at       timestamptz NOT NULL,
  accepted_at      timestamptz,
  accepted_user_id uuid        REFERENCES users(id) ON DELETE SET NULL,
  revoked_at       timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT invitations_not_both CHECK (NOT (accepted_at IS NOT NULL AND revoked_at IS NOT NULL)),
  CONSTRAINT invitations_expiry   CHECK (expires_at > created_at)
);
CREATE UNIQUE INDEX invitations_one_open_per_email
  ON invitations (email) WHERE accepted_at IS NULL AND revoked_at IS NULL;
CREATE INDEX invitations_invited_by_idx ON invitations (invited_by);

CREATE TABLE refresh_tokens (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id      uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  family_id    uuid        NOT NULL,
  token_hash   text        NOT NULL UNIQUE,
  expires_at   timestamptz NOT NULL,
  revoked_at   timestamptz,
  replaced_by  uuid        REFERENCES refresh_tokens(id) ON DELETE SET NULL,
  user_agent   text,
  ip_address   inet,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX refresh_tokens_user_idx   ON refresh_tokens (user_id);
CREATE INDEX refresh_tokens_family_idx ON refresh_tokens (family_id);
CREATE INDEX refresh_tokens_expiry_idx ON refresh_tokens (expires_at) WHERE revoked_at IS NULL;

CREATE TABLE courses (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title        text        NOT NULL CHECK (length(btrim(title)) > 0),
  description  text,
  status       text        NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
  created_by   uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX courses_title_key ON courses (lower(title));
CREATE INDEX courses_created_by_idx ON courses (created_by);

CREATE TABLE topics (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id   uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  title       text        NOT NULL CHECK (length(btrim(title)) > 0),
  position    integer     NOT NULL CHECK (position >= 1),
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, course_id),
  UNIQUE (course_id, position) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE enrollments (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id    uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  user_id      uuid        NOT NULL REFERENCES users(id)   ON DELETE RESTRICT,
  enrolled_by  uuid        REFERENCES users(id) ON DELETE SET NULL,
  enrolled_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (course_id, user_id)
);
CREATE INDEX enrollments_user_idx ON enrollments (user_id);

CREATE TABLE documents (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id      uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  topic_id       uuid,
  filename       text        NOT NULL,
  mime_type      text        NOT NULL,
  size_bytes     bigint      NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 26214400),
  storage_path   text        NOT NULL UNIQUE,
  content_hash   text        NOT NULL,
  status         text        NOT NULL DEFAULT 'uploaded'
                             CHECK (status IN ('uploaded','processing','ready','failed')),
  error_message  text,
  page_count     integer     CHECK (page_count IS NULL OR page_count >= 0),
  chunk_count    integer     NOT NULL DEFAULT 0 CHECK (chunk_count >= 0),
  uploaded_by    uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, course_id),
  UNIQUE (course_id, content_hash),
  FOREIGN KEY (topic_id, course_id) REFERENCES topics (id, course_id),
  CONSTRAINT documents_failed_has_error CHECK (status <> 'failed' OR error_message IS NOT NULL)
);
CREATE INDEX documents_course_status_idx ON documents (course_id, status);
CREATE INDEX documents_topic_idx         ON documents (topic_id);
CREATE INDEX documents_uploaded_by_idx   ON documents (uploaded_by);

CREATE TABLE document_chunks (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id  uuid        NOT NULL,
  course_id    uuid        NOT NULL,
  chunk_index  integer     NOT NULL CHECK (chunk_index >= 0),
  page_number  integer     CHECK (page_number IS NULL OR page_number >= 1),
  heading      text,
  content      text        NOT NULL CHECK (length(content) > 0),
  token_count  integer     NOT NULL CHECK (token_count > 0),
  embedding    vector(1536) NOT NULL,
  tsv          tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
  created_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (document_id, chunk_index),
  UNIQUE (id, course_id),
  FOREIGN KEY (document_id, course_id) REFERENCES documents (id, course_id) ON DELETE CASCADE
);
CREATE INDEX document_chunks_course_idx ON document_chunks (course_id);
CREATE INDEX document_chunks_tsv_idx    ON document_chunks USING gin (tsv);
CREATE INDEX document_chunks_vec_idx    ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE quizzes (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id           uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  title               text        NOT NULL CHECK (length(btrim(title)) > 0),
  description         text,
  difficulty          text        NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy','medium','hard')),
  status              text        NOT NULL DEFAULT 'draft'  CHECK (status IN ('draft','published','archived')),
  time_limit_minutes  integer     CHECK (time_limit_minutes IS NULL OR time_limit_minutes > 0),
  due_at              timestamptz,
  published_at        timestamptz,
  created_by          uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, course_id),
  CONSTRAINT quizzes_published_has_time CHECK (status = 'draft' OR published_at IS NOT NULL)
);
CREATE INDEX quizzes_course_status_idx ON quizzes (course_id, status);
CREATE INDEX quizzes_created_by_idx    ON quizzes (created_by);

CREATE TABLE questions (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  quiz_id           uuid        NOT NULL,
  course_id         uuid        NOT NULL,
  topic_id          uuid,
  position          integer     NOT NULL CHECK (position >= 1),
  type              text        NOT NULL CHECK (type IN ('mcq','fill_blank')),
  text              text        NOT NULL CHECK (length(btrim(text)) > 0),
  options           jsonb,
  correct_index     integer,
  accepted_answers  jsonb,
  explanation       text,
  difficulty        text        NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy','medium','hard')),
  points            numeric(5,2) NOT NULL DEFAULT 1 CHECK (points > 0),
  embedding         vector(1536),
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, quiz_id),
  UNIQUE (quiz_id, position) DEFERRABLE INITIALLY DEFERRED,
  FOREIGN KEY (quiz_id, course_id)  REFERENCES quizzes (id, course_id) ON DELETE CASCADE,
  FOREIGN KEY (topic_id, course_id) REFERENCES topics  (id, course_id),
  CONSTRAINT questions_shape CHECK (
    (type = 'mcq'
      AND options IS NOT NULL AND jsonb_typeof(options) = 'array' AND jsonb_array_length(options) = 4
      AND correct_index BETWEEN 0 AND 3
      AND accepted_answers IS NULL)
    OR
    (type = 'fill_blank'
      AND accepted_answers IS NOT NULL AND jsonb_typeof(accepted_answers) = 'array'
      AND jsonb_array_length(accepted_answers) >= 1
      AND options IS NULL AND correct_index IS NULL)
  )
);
CREATE INDEX questions_topic_idx ON questions (topic_id);

CREATE TABLE question_sources (
  question_id  uuid NOT NULL REFERENCES questions(id)       ON DELETE CASCADE,
  chunk_id     uuid NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
  PRIMARY KEY (question_id, chunk_id)
);
CREATE INDEX question_sources_chunk_idx ON question_sources (chunk_id);

CREATE TABLE attempts (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  quiz_id         uuid        NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
  user_id         uuid        NOT NULL REFERENCES users(id)   ON DELETE RESTRICT,
  status          text        NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress','submitted')),
  question_order  jsonb       NOT NULL CHECK (jsonb_typeof(question_order) = 'array'),
  started_at      timestamptz NOT NULL DEFAULT now(),
  expires_at      timestamptz,
  submitted_at    timestamptz,
  score           numeric(6,2) CHECK (score >= 0),
  max_score       numeric(6,2) CHECK (max_score >= 0),
  UNIQUE (id, quiz_id),
  UNIQUE (quiz_id, user_id),
  CONSTRAINT attempts_score_le_max CHECK (score IS NULL OR max_score IS NULL OR score <= max_score),
  CONSTRAINT attempts_submitted_complete CHECK (
    status = 'in_progress' OR (submitted_at IS NOT NULL AND score IS NOT NULL AND max_score IS NOT NULL))
);
CREATE INDEX attempts_user_idx ON attempts (user_id);

CREATE TABLE attempt_answers (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  attempt_id      uuid        NOT NULL,
  question_id     uuid        NOT NULL,
  quiz_id         uuid        NOT NULL,
  answer          jsonb       NOT NULL,
  is_correct      boolean,
  points_awarded  numeric(5,2) CHECK (points_awarded >= 0),
  answered_at     timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  UNIQUE (attempt_id, question_id),
  FOREIGN KEY (attempt_id,  quiz_id) REFERENCES attempts  (id, quiz_id) ON DELETE CASCADE,
  FOREIGN KEY (question_id, quiz_id) REFERENCES questions (id, quiz_id) ON DELETE CASCADE
);
CREATE INDEX attempt_answers_question_idx ON attempt_answers (question_id);

CREATE TABLE assignments (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id     uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  title         text        NOT NULL CHECK (length(btrim(title)) > 0),
  instructions  text        NOT NULL,
  tasks         jsonb       NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(tasks) = 'array'),
  model_answer  text,
  status        text        NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','archived')),
  due_at        timestamptz,
  created_by    uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX assignments_course_status_idx ON assignments (course_id, status);
CREATE INDEX assignments_created_by_idx    ON assignments (created_by);

CREATE TABLE assignment_criteria (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  assignment_id  uuid         NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  position       integer      NOT NULL CHECK (position >= 1),
  name           text         NOT NULL,
  description    text,
  max_marks      numeric(6,2) NOT NULL CHECK (max_marks > 0),
  UNIQUE (assignment_id, position) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE submissions (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  assignment_id  uuid        NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  user_id        uuid        NOT NULL REFERENCES users(id)       ON DELETE RESTRICT,
  text_answer    text,
  file_path      text,
  is_late        boolean     NOT NULL DEFAULT false,
  status         text        NOT NULL DEFAULT 'submitted' CHECK (status IN ('submitted','ai_graded','graded')),
  ai_grade       jsonb,
  final_marks    numeric(6,2) CHECK (final_marks >= 0),
  feedback       text,
  graded_by      uuid        REFERENCES users(id) ON DELETE SET NULL,
  submitted_at   timestamptz NOT NULL DEFAULT now(),
  graded_at      timestamptz,
  updated_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, assignment_id),
  UNIQUE (assignment_id, user_id),
  CONSTRAINT submissions_has_content CHECK (text_answer IS NOT NULL OR file_path IS NOT NULL),
  CONSTRAINT submissions_graded_complete CHECK (status <> 'graded' OR (final_marks IS NOT NULL AND graded_at IS NOT NULL))
);
CREATE INDEX submissions_user_idx      ON submissions (user_id);
CREATE INDEX submissions_status_idx    ON submissions (assignment_id, status);
CREATE INDEX submissions_graded_by_idx ON submissions (graded_by);

CREATE TABLE submission_scores (
  submission_id    uuid NOT NULL,
  assignment_id    uuid NOT NULL,
  criterion_id     uuid NOT NULL REFERENCES assignment_criteria(id) ON DELETE CASCADE,
  ai_score         numeric(6,2) CHECK (ai_score >= 0),
  ai_justification text,
  final_score      numeric(6,2) CHECK (final_score >= 0),
  comment          text,
  PRIMARY KEY (submission_id, criterion_id),
  FOREIGN KEY (submission_id, assignment_id) REFERENCES submissions (id, assignment_id) ON DELETE CASCADE
);
CREATE INDEX submission_scores_criterion_idx ON submission_scores (criterion_id);

CREATE TABLE tutor_conversations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id   uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  user_id     uuid        NOT NULL REFERENCES users(id)   ON DELETE RESTRICT,
  title       text        NOT NULL DEFAULT 'New conversation',
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX tutor_conversations_user_course_idx ON tutor_conversations (user_id, course_id, updated_at DESC);
CREATE INDEX tutor_conversations_course_idx      ON tutor_conversations (course_id);

CREATE TABLE tutor_messages (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid        NOT NULL REFERENCES tutor_conversations(id) ON DELETE CASCADE,
  role             text        NOT NULL CHECK (role IN ('user','assistant')),
  content          text        NOT NULL,
  grounded         boolean,
  guardrail_flags  jsonb,
  input_tokens     integer     CHECK (input_tokens  >= 0),
  output_tokens    integer     CHECK (output_tokens >= 0),
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX tutor_messages_conversation_idx ON tutor_messages (conversation_id, created_at);

CREATE TABLE tutor_message_citations (
  message_id  uuid    NOT NULL REFERENCES tutor_messages(id)   ON DELETE CASCADE,
  rank        integer NOT NULL CHECK (rank >= 1),
  chunk_id    uuid    REFERENCES document_chunks(id) ON DELETE SET NULL,
  snippet     text    NOT NULL,
  PRIMARY KEY (message_id, rank)
);
CREATE INDEX tutor_message_citations_chunk_idx ON tutor_message_citations (chunk_id);

CREATE TABLE ai_jobs (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  type          text        NOT NULL
                CHECK (type IN ('ingest','quiz_generation','assignment_generation','grading','evaluation')),
  status        text        NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
  course_id     uuid        REFERENCES courses(id) ON DELETE CASCADE,
  payload       jsonb       NOT NULL,
  result        jsonb,
  error         text,
  attempts      integer     NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  max_attempts  integer     NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
  run_after     timestamptz NOT NULL DEFAULT now(),
  locked_by     text,
  locked_at     timestamptz,
  created_by    uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at    timestamptz NOT NULL DEFAULT now(),
  started_at    timestamptz,
  finished_at   timestamptz,
  updated_at    timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ai_jobs_attempts_le_max CHECK (attempts <= max_attempts + 1)
);
CREATE INDEX ai_jobs_claim_idx   ON ai_jobs (run_after, created_at) WHERE status = 'queued';
CREATE INDEX ai_jobs_stuck_idx   ON ai_jobs (locked_at) WHERE status = 'running';
CREATE INDEX ai_jobs_creator_idx ON ai_jobs (created_by, created_at DESC);
CREATE INDEX ai_jobs_course_idx  ON ai_jobs (course_id);

CREATE TABLE eval_cases (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id          uuid        NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  question           text        NOT NULL,
  reference_answer   text        NOT NULL,
  reference_context  text,
  created_by         uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX eval_cases_course_idx ON eval_cases (course_id);

CREATE TABLE evaluation_runs (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id    uuid        REFERENCES courses(id) ON DELETE CASCADE,
  job_id       uuid        REFERENCES ai_jobs(id) ON DELETE SET NULL,
  status       text        NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','completed','failed')),
  config       jsonb,
  metrics      jsonb,
  created_by   uuid        REFERENCES users(id) ON DELETE SET NULL,
  created_at   timestamptz NOT NULL DEFAULT now(),
  finished_at  timestamptz
);
CREATE INDEX evaluation_runs_course_idx ON evaluation_runs (course_id, created_at DESC);

CREATE TABLE evaluation_results (
  run_id    uuid NOT NULL REFERENCES evaluation_runs(id) ON DELETE CASCADE,
  case_id   uuid NOT NULL REFERENCES eval_cases(id)      ON DELETE CASCADE,
  answer    text,
  contexts  jsonb,
  metrics   jsonb,
  error     text,
  PRIMARY KEY (run_id, case_id)
);
CREATE INDEX evaluation_results_case_idx ON evaluation_results (case_id);

CREATE TABLE usage_events (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id        uuid        REFERENCES users(id)   ON DELETE SET NULL,
  course_id      uuid        REFERENCES courses(id) ON DELETE SET NULL,
  job_id         uuid        REFERENCES ai_jobs(id) ON DELETE SET NULL,
  kind           text        NOT NULL
                 CHECK (kind IN ('embedding','tutor','quiz_generation','assignment_generation','grading','evaluation','rerank')),
  model          text        NOT NULL,
  input_tokens   integer     NOT NULL DEFAULT 0 CHECK (input_tokens  >= 0),
  output_tokens  integer     NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
  cost_usd       numeric(10,6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
  latency_ms     integer     CHECK (latency_ms >= 0),
  created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX usage_events_created_idx     ON usage_events (created_at);
CREATE INDEX usage_events_user_idx        ON usage_events (user_id, created_at);
CREATE INDEX usage_events_kind_idx        ON usage_events (kind, created_at);
CREATE INDEX usage_events_course_idx      ON usage_events (course_id);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['users','courses','topics','documents','quizzes','questions',
                           'attempt_answers','assignments','submissions',
                           'tutor_conversations','ai_jobs']
  LOOP
    EXECUTE format('CREATE TRIGGER %I BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at()',
                   t || '_set_updated_at', t);
  END LOOP;
END $$;

CREATE OR REPLACE FUNCTION protect_last_super_admin() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.role = 'super_admin' AND OLD.is_active
     AND (TG_OP = 'DELETE' OR NEW.role <> 'super_admin' OR NOT NEW.is_active)
     AND NOT EXISTS (SELECT 1 FROM users WHERE role = 'super_admin' AND is_active AND id <> OLD.id)
  THEN
    RAISE EXCEPTION 'cannot remove, demote or deactivate the last active super_admin';
  END IF;
  RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER users_protect_last_super_admin
  BEFORE UPDATE OR DELETE ON users FOR EACH ROW EXECUTE FUNCTION protect_last_super_admin();

DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', r.tablename);
  END LOOP;
END $$;
"""


def upgrade() -> None:
    for statement in split_pg_statements(SCHEMA_SQL):
        op.execute(statement)


def downgrade() -> None:
    for table in (
        "usage_events",
        "evaluation_results",
        "evaluation_runs",
        "eval_cases",
        "ai_jobs",
        "tutor_message_citations",
        "tutor_messages",
        "tutor_conversations",
        "submission_scores",
        "submissions",
        "assignment_criteria",
        "assignments",
        "attempt_answers",
        "attempts",
        "question_sources",
        "questions",
        "quizzes",
        "document_chunks",
        "documents",
        "enrollments",
        "topics",
        "courses",
        "refresh_tokens",
        "invitations",
        "users",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP FUNCTION IF EXISTS protect_last_super_admin() CASCADE")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at() CASCADE")
