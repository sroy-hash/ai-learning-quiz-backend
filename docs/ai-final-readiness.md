# AI Layer Final Readiness & Backend Handover

Branch: `ai-integration`  
Deterministic test baseline: **240 passed, 1 skipped** (`ai-dev`, Python 3.12.16, `pip check` clean, `compileall` clean).  
Skipped test: `tests/tutor/test_llm_connection.py:90` (intentional opt-in `RUN_REAL_LLM_TESTS=1`).

---

## 1. Requirements Coverage Matrix

Status labels:
- **IMPLEMENTED AND VERIFIED**
- **IMPLEMENTED BUT LIVE VERIFICATION PENDING**
- **BLOCKED BY EXTERNAL DEPENDENCY**
- **DEFERRED TO BACKEND INTEGRATION**

| Area | Requirement | Status |
|---|---|---|
| Shared LLM | Azure OpenAI adapter (chat, structured JSON, streaming, embeddings, truncation check, retries) | **IMPLEMENTED BUT LIVE VERIFICATION PENDING** (credentials required) |
| Shared LLM | OpenAI adapter (`OpenAIAdapter`, `AsyncOpenAI`) | **IMPLEMENTED BUT LIVE VERIFICATION PENDING** (credentials required) |
| Shared LLM | Anthropic adapter (`AnthropicAdapter`, Messages API + SSE streaming; `embed()` raises `NotImplementedError`) | **IMPLEMENTED BUT LIVE VERIFICATION PENDING** (credentials required) |
| Shared LLM | Ollama adapter (`chat`, `chat_stream`, `embed`, `num_predict`, `done_reason='length'`) | **IMPLEMENTED AND VERIFIED** (live smoke tested) |
| Shared LLM | Independent `EMBEDDING_PROVIDER` / `JUDGE_PROVIDER` config & usage logging | **IMPLEMENTED AND VERIFIED** (deterministic) |
| Ingestion | PDF, DOCX, TXT, MD parsing, header/footer removal, sentence-aware chunking (800/120), PII masking (email/phone/card/SSN/secret) | **IMPLEMENTED AND VERIFIED** |
| Ingestion | Upload-time prompt-injection detection (rules + optional small-model classifier) + warning metadata | **IMPLEMENTED AND VERIFIED** |
| Ingestion | Idempotent delete+insert, vector-count validation, status transitions (`processing`/`ready`/`failed`) | **IMPLEMENTED AND VERIFIED** |
| Ingestion | 50-page PDF under 2 minutes | **IMPLEMENTED BUT LIVE VERIFICATION PENDING** (local stub-embedding run: `0.102s`; live embedding run not yet measured) |
| Retrieval | Keyword (`ts_rank_cd`, **not** BM25), dense, hybrid, RRF (`k=60`), optional reranker, `org_id`+`course_id` isolation, suspicious-chunk exclusion | **IMPLEMENTED AND VERIFIED** |
| Retrieval | `ChunkRepository` SQL updated for single-org `01_schema.sql` | **DEFERRED TO BACKEND INTEGRATION** (awaiting single-org confirmation) |
| Quiz | Typed schemas (`MCQ`/`FillBlank`/`Mixed`), counts, single blank, explanation consistency, default semantic judge, `save_node` guard, language enforcement | **IMPLEMENTED AND VERIFIED** (deterministic; `qwen2.5:1.5b` live limits documented) |
| Quiz | Single-question `regenerate_question()` with hint & semantic duplicate check | **IMPLEMENTED AND VERIFIED** (deterministic) |
| Quiz | 30-question mixed quiz (27 MCQ + 3 fill-blank) with configurable `generation_batch_size` & `check_mcq_balance()` | **IMPLEMENTED AND VERIFIED** (deterministic); live run pending capable model |
| Assignments | Generation (`AssignmentDraft` + optional `RubricDraft`), per-task `max_marks` reconciliation, source checks, language enforcement | **IMPLEMENTED AND VERIFIED** (deterministic); `qwen2.5:1.5b` live CPU timeout |
| Assignments | Rubric-based grading (`evaluate_assignment_submission()`), grading-manipulation guardrails, separate AI feedback vs trainer final score | **IMPLEMENTED AND VERIFIED** (2-for-2 live PASS on `qwen2.5:1.5b`) |
| Assignments | Repeated grading consistency (`<= 1.0` mark delta) | **IMPLEMENTED BUT LIVE VERIFICATION PENDING** (deterministic helper ready; live run requires capable model) |
| Tutor | LangGraph flow, mandatory grounding (`require_grounding=True`), source-specific citation judging, PII masking across input/history/summary, user-role `<conversation_summary>`, `guardrail_flags` persistence contract | **IMPLEMENTED AND VERIFIED** (incl. live `8_tutor_grounded`, `9_tutor_followup`, `10_tutor_unsupported`) |
| Tutor | True real-time provider token streaming with grounding retraction UX | **DEFERRED TO BACKEND INTEGRATION** (`chat_stream()` exists; `stream_tutor()` intentionally uses `buffered_validated`) |
| Guardrails | Email/phone/card/SSN/secret masking, direct/indirect injection, role impersonation, grading/quiz manipulation, abuse, empty/long input (5 trigger + 5 normal tests each) | **IMPLEMENTED AND VERIFIED** |
| Evaluation | Deterministic quiz/tutor/assignment/guardrail/consistency/usage evaluators + 30-case synthetic dev dataset (`SYNTHETIC_DEV_EVAL_CASES`) | **IMPLEMENTED AND VERIFIED** |
| Evaluation | Official RAGAS run on Q1's 30-case hand-reviewed dataset | **BLOCKED BY EXTERNAL DEPENDENCY** (`ragas` not installed, `RUN_EVAL_LLM=1`, Q1 dataset absent) |
| MCP Server | Official `mcp` v2 SDK (`MCPServer`): `search_course_material`, `list_quizzes`, `generate_practice_question`, `course://{course_id}/topics`, `explain_topic`, stdio transport, fail-closed `MCPPrincipal`, learner answer-key stripping | **IMPLEMENTED AND VERIFIED** (automated discovery, invocation, & auth tests) |
| MCP Server | Authenticated streamable HTTP deployment middleware | **DEFERRED TO BACKEND INTEGRATION** |
| Database / Auth / API | FastAPI routes, JWT/RBAC, migrations, `usage_events` sink, `ai_jobs` worker | **DEFERRED TO BACKEND INTEGRATION** |

---

## 2. Exact Public Entry Points for Backend Integration

All signatures derived directly from implemented code:

1. **`app.ai.ingestion.ingest_document(document_id, *, doc_repo, chunk_repo, chunk_tokens, chunk_overlap, injection_classifier=None) -> IngestResult`**
2. **`app.ai.retrieval.HybridRetriever.retrieve(*, org_id, course_id, query, mode="hybrid", top_k=None, min_score=None, user_id=None) -> list[RetrievedChunk]`**
3. **`app.ai.retrieval.HybridTutorRetrieverAdapter(retriever, *, mode="hybrid", top_k=None, min_score=None)`** (async `(query, org_id, course_id) -> list[ContextChunk]`)
4. **`app.ai.retrieval.TopicRetrieverAdapter(repository)`** (`get_topic_chunks(org_id, course_id, topic_ids) -> list[SourceChunk]`)
5. **`app.ai.quiz.generate_quiz(org_id, course_id, created_by, topic_ids, mcq_count, fill_blank_count, difficulty, *, retriever, llm, repository, language="en", split_mixed_batches=False, generation_batch_size=None, semantic_judge=None, enable_semantic_validation=True) -> UUID`**
6. **`app.ai.quiz.regenerate_question(*, org_id, question, chunks, accepted_questions=None, existing_embeddings=None, difficulty="medium", hint=None, language="en", llm, semantic_judge=None, enable_semantic_validation=True, max_attempts=2, duplicate_threshold=0.90) -> MCQQuestion | FillBlankQuestion`**
7. **`app.ai.assignments.generate_assignment(*, org_id, course_id, created_by, topic_ids, task_count, difficulty, learning_objectives, retriever, llm, repository=None, rubric=None, language="en") -> tuple[GeneratedAssignment, UUID | None]`**
8. **`app.ai.assignments.evaluate_assignment_submission(*, org_id, course_id, assignment_id, submission_id, assignment, submission_text, llm, repository=None) -> tuple[AssignmentEvaluation, UUID | None]`**
9. **`app.ai.tutor.run_tutor(*, org_id, course_id, question, retriever, llm, history=None, memory_summary=None, conversation_id=None, conversation_repo=None, grounding_checker=None, require_grounding=True, summarize_overflow=False) -> TutorResult`**
10. **`app.ai.tutor.stream_tutor(...) -> AsyncIterator[TutorEvent]`** (yields `TokenEvent`, `CitationsEvent`, `DoneEvent`)
11. **`app.ai.evaluation.run_ragas_evaluation(cases, *, tutor_runner, config=None, ragas_evaluator=None) -> EvaluationRunOutput`**
12. **`app.ai.mcp_server.build_mcp_server(deps, *, name="ai-learning-quiz-mcp") -> MCPServer`** / **`run_stdio_server(deps)`**

---

## 3. Provider Capabilities

| Provider | `chat` | `structured_output` | `chat_stream` | `embed` |
|---|---|---|---|---|
| `azure_openai` (default) | Yes | Yes (`json_object` + truncation check) | Yes | Yes (`1536d` for `text-embedding-3-small`) |
| `openai` | Yes | Yes (`json_object` + truncation check) | Yes | Yes |
| `anthropic` | Yes | Yes (system JSON instruction + truncation check) | Yes (SSE) | **No** (`NotImplementedError`; configure `EMBEDDING_PROVIDER`) |
| `ollama` (local dev) | Yes | Yes (`format` JSON schema + `done_reason='length'`) | Yes | Yes (`768d` for `nomic-embed-text`) |

Never mix `768d` local embeddings with `1536d` production vectors. Never pad or truncate embeddings.

---

## 4. MCP Setup & Security

- Uses official MCP Python SDK **v2** (`mcp>=2.0,<3.0`, `from mcp.server.mcpserver import MCPServer`).
- Logs strictly to `stderr` (`stdout` reserved for stdio protocol).
- Fails closed without a trusted authenticated `MCPPrincipal` and enforces `course_id` authorization.
- Strips `answer_key` from `list_quizzes` and omits `correct_index` / `accepted_answers` / `explanation` from `generate_practice_question` for `learner` principals.
- Future HTTP deployment must attach backend auth middleware injecting `MCPPrincipal` (`streamable_http_config()` returns `requires_auth_middleware=True`).

---

## 5. Backend Integration Checklist & Open Decisions

- [ ] Confirm single-organisation `01_schema.sql` (v2) vs multi-tenant `org_id` before removing `org_id` from `app/ai/` and updating `ChunkRepository` SQL.
- [ ] Confirm production `EMBEDDING_MODEL` matching `vector(1536)`.
- [ ] Wire `DocumentForIngestion` (`filename`, `topic_id`), `DocumentStatus.UPLOADED`, and `documents.error_message` constraint.
- [ ] Map `source_chunk_ids` → `question_sources(question_id, chunk_id)`.
- [ ] Map `assignment_criteria` + `submission_scores(ai_score, ai_justification, final_score, comment)`.
- [ ] Map tutor citations → `tutor_message_citations(message_id, rank, chunk_id, snippet)` and persist `grounded`, `guardrail_flags`, `input_tokens`, `output_tokens`.
- [ ] Decide where/whether `tutor_conversations.summary` is stored.
- [ ] Map AI `caller` strings onto the 7 allowed `usage_events.kind` values via `set_usage_sink()`.
- [ ] Implement FastAPI routes, SSE transport, JWT/RBAC, rate limits, `ai_jobs` worker, and MCP HTTP auth middleware.
- [ ] Provide Azure OpenAI credentials (or approved stronger local model) for live verification of 30-question quiz, grading consistency, and Q1 RAGAS evaluation.
