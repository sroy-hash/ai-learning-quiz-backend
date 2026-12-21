# AI Backend Contracts & Unresolved Decisions

This document defines the exact contracts required between the AI layer (`app/ai/`) and the backend (`app/api/`, `app/models/`, `app/services/`, `app/workers/`). The AI layer does **not** implement FastAPI routes, authentication, database schemas, or migrations.

## 1. Identifiers & Cross-Module Normalization

- Retrieval and quiz modules use `uuid.UUID` for `org_id`, `course_id`, `document_id`, `topic_id`, and `chunk_id`.
- Ingestion, shared LLM usage logging, and the tutor currently pass string IDs.
- Module boundaries perform explicit validation via `app.ai.contracts.common.parse_uuid()` and `to_uuid_str()`. No arbitrary fallback UUIDs are generated in production.

## 2. Backend Persistence Responsibilities

### 2.1 Documents & Chunks (Ingestion + Retrieval)

- **Contracts:** `DocumentForIngestion`, `DocumentRepository`, `ChunkRepository` (`app/ai/ingestion/repository.py`) and `ChunkRepositoryProtocol` (`app/ai/retrieval/schemas.py`).
- **Required fields & metadata gaps to close in the backend:**
  - `document_chunks.id` (`chunk_id` UUID) persisted on insert and returned consistently to both retrieval consumers.
  - `documents.filename` (currently `DocumentForIngestion` only carries `file_path`; tests derive `Path(file_path).name`).
  - `documents.status` enum/values: `processing`, `ready`, `failed`. **Only chunks from `ready` documents may be retrieved.**
  - `document_chunks.org_id` and `document_chunks.course_id` enforced in every SQL query (multi-tenant isolation).
  - `document_chunks.tsv` full-text vector for PostgreSQL keyword search (`ts_rank_cd` with `plainto_tsquery('english', :query)` — note this is PostgreSQL full-text cover-density ranking, **not** true BM25).
  - Idempotent re-ingestion: `delete_chunks_for_document(document_id)` followed by `insert_chunks(chunks)` executed safely within a transaction/unit of work.

### 2.2 Production Vector Dimensions & Embedding Consistency

- **Observed local Ollama model (`nomic-embed-text`):** **768** dimensions.
- **Documented production database column (`text-embedding-3-small`):** **1536** dimensions.
- **Hard rule:** Do **not** mix embeddings from different models or dimensions, and do **not** pad or truncate vectors. The backend schema dimension must match the deployed `EMBEDDING_MODEL`.
- `app.ai.contracts.common.validate_embedding_dimensions()` raises `ValueError` on any mismatch.

### 2.3 Topic-to-Document Relationships (Quiz Generation)

- Quiz generation requires **topic-scoped** retrieval (`get_topic_chunks(org_id, course_id, topic_ids)`), **not** natural-language query search.
- `app.ai.retrieval.schemas.RetrievedChunk` does not include `topic_id`.
- **Contract provided:** `TopicChunkRecord`, `TopicChunkRepositoryProtocol`, and `TopicRetrieverAdapter` (`app/ai/retrieval/topic_adapter.py`).
- **Backend responsibility:** Maintain the genuine document-to-topic (or chunk-to-topic) relationship table/join and implement `get_chunks_for_topics(org_id, course_id, topic_ids)` filtering on `org_id`, `course_id`, `topic_ids`, and `documents.status = 'ready'`.

### 2.4 Quizzes & Question Embeddings

- **Contract:** `QuizRepository` (`app/ai/quiz/dependencies.py`).
- `get_existing_question_embeddings(org_id, course_id) -> list[list[float]]` returns embeddings of existing questions in that org+course for duplicate detection (cosine similarity >= `0.90`).
- `save_quiz(org_id, course_id, created_by, difficulty, quiz, embeddings) -> UUID` persists validated quizzes as **draft** only. Never called for invalid/partial quizzes.

### 2.5 Tutor Conversations & Memory Summaries

- **Contract:** `ConversationRepository` (`app/ai/tutor/schemas.py`):
  - `get_history(org_id, course_id, conversation_id) -> list[ChatMessage]`
  - `get_summary(org_id, course_id, conversation_id) -> str | None`
  - `save_turn(org_id, course_id, conversation_id, user_message, assistant_message, citations, grounded=True, guardrail_flags=None, summary=None) -> None`
- Grounding is **mandatory by default** (`require_grounding=True`). If `grounding_checker` is missing or raises, the tutor fails safely to `NOT_FOUND_MESSAGE` with `guardrail_flags` recording `grounding_verifier_missing` or `grounding_verifier_unavailable`.
- PII is masked across learner input, conversation history, and summaries before model calls. Untrusted summaries are placed inside `<conversation_summary>` in user context (never in `system` messages). Production logs emit metadata only (IDs, lengths, timings, token counts, error types).
- Citation JSON format (for `tutor_messages.citations` jsonb):
  ```json
  [{"chunk_id": "...", "document": "...", "page": 1}]
  ```
- Memory window: AI uses the latest `6` messages (`MAX_RECENT_MESSAGES = 6`) verbatim; older messages may be summarized via the shared LLM. The backend owns storing the summary (no unapproved DB column names are assumed in `app/ai/`).

### 2.6 Usage Event Persistence

- `app.ai.llm.usage.set_usage_sink(sink)` accepts a `Callable[[UsageRecord], None]`.
- `app.ai.llm.chat_stream()` yields raw text chunks directly from the provider and records usage on completion or error (`duration_ms` measured; token counts remain `0` when provider streaming omits usage metadata).
- Until wired to a `usage_events` repository at API/worker startup, usage records are logged as structured JSON via `ai.llm.usage`.

### 2.7 Assignments & Rubric Evaluation

- **Contracts:** `AssignmentRepository`, `GeneratedAssignment`, `AssignmentTask` (optional `max_marks` validated against rubric total when supplied), `RubricCriterion`, `AssignmentEvaluation`, `CriterionEvaluation` (`app/ai/assignments/schemas.py`).
- `save_assignment(org_id, course_id, created_by, assignment, status="draft") -> UUID` persists validated draft assignments.
- `save_evaluation_feedback(org_id, course_id, assignment_id, submission_id, evaluation) -> UUID` stores AI-generated rubric feedback **separately** from final grade persistence.
- Callers/trainers supply `RubricCriterion(name, description, max_points)` explicitly. The AI layer never invents grading weights or overrides backend grade approval.

### 2.8 Evaluation Harness

- `app.ai.evaluation` exposes deterministic evaluators (`evaluate_quiz_outputs`, `evaluate_tutor_outputs`, `evaluate_assignment_outputs`), `check_ragas_availability()`, and the opt-in Q1-compatible runner `run_ragas_evaluation(cases, tutor_runner=..., config=..., ragas_evaluator=...)` matching `eval_cases` / `evaluation_results` / `evaluation_runs` in `01_schema.sql`.
- Documented RAGAS targets: `faithfulness >= 0.85`, `answer_relevancy >= 0.85`, `context_precision >= 0.70`, `context_recall >= 0.70`.
- Model-dependent RAGAS scores remain `not_measured` until opt-in execution (`RUN_EVAL_LLM=1`) with `ragas` installed and a judge model configured.

### 2.9 Auth, Authorization, API Endpoints & Streaming Transport

- Backend owns JWT/RBAC authentication, verifying the caller belongs to `org_id` and is enrolled/assigned to `course_id`.
- Backend owns FastAPI endpoints, SSE/WebSocket transport, and mapping `LLMUnavailableError` to HTTP `502 llm_unavailable`.
- **Current tutor delivery:** **buffered and validated** (`delivery_mode="buffered_validated"`). The complete answer passes citation validation and grounding verification before `TokenEvent`, `CitationsEvent`, and `DoneEvent` are yielded.
- **Direct provider streaming:** `app.ai.llm.chat_stream()` and `app.ai.tutor.make_stream_llm()` exist for raw token streaming when pre-response grounding checks are not required.
- **Exact tutor event order:**
  ```json
  {"type": "token", "text": "..."}
  {"type": "citations", "citations": [{"chunk_id": "...", "document": "...", "page": 1}]}
  {"type": "done"}
  ```

## 3. Unresolved Design Decisions (Requires Team Agreement)

1. **True streaming vs. pre-response grounding validation:** `app.ai.llm` currently has no streaming API, and streaming tokens before grounding checks trades off safety/retraction UX against first-token latency targets (TTFT target is **not** met with buffered delivery).
2. **Conversation memory ownership:** Whether the backend or worker triggers summarization of messages older than 6 turns, and where the summary field lives in the DB schema.
3. **Citation access permissions:** Whether learners may inspect/download source pages behind citations (and how signed URLs/redaction apply if a document is later unpublished or deleted).
4. **Retrieval relevance threshold tuning:** Mode-specific defaults (`min_rrf_score=0.01`, `min_dense_score=0.25`, `min_keyword_score=0.01`) require tuning against a real course evaluation dataset and RAGAS run.
5. **Production embedding model selection:** Confirm whether production standardizes on Azure OpenAI `text-embedding-3-small` (1536d) or another model, and lock the pgvector column dimension accordingly.
6. **Durable usage logging ownership:** Confirm sync vs. async persistence strategy for `set_usage_sink()` (e.g., background queue vs. direct DB write) so LLM calls are not blocked or dropped.
