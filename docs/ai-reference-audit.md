# AI Reference Documents & `01_schema.sql` Compatibility Audit

Audited against the six project reference files in `docs/project-reference/` (not committed):
- `01_schema.sql` (Database schema v2 — **single organisation: Nisum**)
- `AI Learning & Quiz Platform Project Master Document (2).pdf` (18 pages)
- `AI Team Guide AI Learning & Quiz Platform (1).pdf` (10 pages)
- `Backend Team Guide AI Learning & Quiz Platform (1).pdf` (11 pages)
- `DevOps and QA Team Guide AI Learning & Quiz Platform (1).pdf` (7 pages)
- `Frontend Team Guide AI Learning & Quiz Platform (1).pdf` (9 pages)

> **Security boundary rule:** Existing `org_id` + `course_id` isolation filters and LLM usage attribution remain **strictly preserved** in `app/ai/` until the team formally confirms migrating to the single-organisation `01_schema.sql` v2 architecture.

---

## 1. AI Requirements Coverage Audit

| Requirement (AI Team Guide / Master Doc) | Tier | Current Implementation | Status |
|---|---|---|---|
| Shared `llm` module (chat, structured output, embeddings, streaming, retries, timeouts, usage logging) | Must | `app/ai/llm/` (Azure OpenAI default + Ollama implemented; OpenAI/Anthropic intentional stubs) | **COMPLETE** (Azure/Ollama) |
| Ingestion: PDF, DOCX, TXT, MD page-by-page parsing | Must | `app/ai/ingestion/parsing.py` | **COMPLETE** |
| Ingestion: cleaning (headers/footers, line joining, blank collapse, **PII masking incl. card-like numbers**) | Must | `app/ai/ingestion/cleaning.py` reusing `app/ai/guardrails.mask_pii()` | **COMPLETE** |
| Ingestion: sentence-aware chunking (~800 tokens, 120 overlap, no cross-doc bleed) | Must | `app/ai/ingestion/chunking.py` (approx `chars/4` tokenizer) | **COMPLETE** |
| Ingestion: batch embedding (64), vector-count validation, idempotent delete+insert, status transitions | Must | `app/ai/ingestion/pipeline.py` | **COMPLETE** |
| Hybrid retrieval: keyword (`ts_rank_cd`, top 20) + dense (cosine, top 20) + RRF (`k=60`) + optional rerank (top 10) + select top 5 | Must | `app/ai/retrieval/` | **COMPLETE** |
| Tutor LangGraph: input checks, `guardrail_flags`, memory (last 6 + summary), query rewrite, retrieval, `NOT_FOUND_MESSAGE`, citation validation, grounding + 1 retry | Must | `app/ai/tutor/` (`buffered_validated` delivery; `chat_stream()` exists in `app/ai/llm`) | **COMPLETE** (buffered) / **PARTIAL** (true grounded streaming) |
| Quiz generation: typed schemas (`MCQ`/`FillBlank`/`Mixed`), counts, 4 distinct options, single blank, source/topic checks, duplicate detection (cosine >= 0.90), bounded repair (2), default semantic judge, `save_node` guard, language enforcement | Must | `app/ai/quiz/` | **COMPLETE** |
| Quiz `Regenerate question` entry point (single question + optional hint) | Must | `app/ai/quiz/pipeline.py:regenerate_question()` | **COMPLETE** |
| Quiz balance check (option lengths ~15%, answer position distribution) | Should | `app/ai/quiz/quality.py:check_mcq_balance()` (advisory) | **COMPLETE** |
| Assignments: generation with tasks + rubric + validation + bounded repair | Should | `app/ai/assignments/` (compact `AssignmentDraft` + optional `RubricDraft`) | **COMPLETE** (deterministic); `qwen2.5:1.5b` live CPU timeout |
| Assignments: rubric-based evaluation (low temp, feedback separate from final grade) | Should | `app/ai/assignments/pipeline.py:evaluate_assignment_submission()` | **COMPLETE** (2-for-2 live PASS on `qwen2.5:1.5b`) |
| Shared guardrails: email/phone/card masking, prompt injection, abuse, untrusted-data delimiters, `guardrail_flags`, **5 trigger + 5 normal tests each** | Should | `app/ai/guardrails/text.py` + `tests/ai/test_guardrails.py` | **COMPLETE** |
| Evaluation harness: deterministic metrics + RAGAS targets (`0.85/0.85/0.70/0.70`) | Should | `app/ai/evaluation/` (RAGAS opt-in; **not measured** — `ragas` not installed & no Q1 30-case dataset) | **PARTIAL** |
| MCP server (`search_course_material`, `list_quizzes`, `generate_practice_question`, `course://{id}/topics`, `explain_topic`) | Stretch | Not started | **NOT IMPLEMENTED (Stretch)** |
| Provider-independent live tests (Ollama & Azure OpenAI) | QA | `tests/ai/integration/live_provider_smoke.py` + `live_ollama_smoke.py` | **COMPLETE** (Azure live blocked pending credentials) |
| Small-model live quality (10-question quiz < 60s, 90% accepted without edits) | Demo | `qwen2.5:1.5b` CPU fails multi-question indexing, cloze blanks, and nested assignment JSON | **BLOCKED on model quality/credentials** (recommend Azure `gpt-4o-mini`) |

---

## 2. Multi-Tenant Guides vs. Revised Single-Organisation `01_schema.sql` (v2)

| Table / Area | Original Multi-Tenant Guides | Revised `01_schema.sql` (v2 — Single Org: Nisum) | AI Impact / Outdated Contract |
|---|---|---|---|
| **Tenancy / `org_id`** | `organizations`, `memberships`, `org_id` on every table, JWT, query | **Removed completely.** Single org (Nisum); `users.role` (`super_admin`, `admin`, `trainer`, `learner`) | **DO NOT remove `org_id` in `app/ai/` yet.** Needs explicit architecture confirmation. |
| **`documents`** | `org_id`, `course_id`, `status` (`processing`/`ready`/`failed`) | Adds `uploaded` initial status (`uploaded`/`processing`/`ready`/`failed`), `topic_id` (single nullable FK `(topic_id, course_id)`), `filename`, `mime_type`, `size_bytes <= 25MB`, `storage_path`, `content_hash`, `page_count`, `chunk_count`, `CHECK (status <> 'failed' OR error_message IS NOT NULL)` | `DocumentForIngestion` lacks `filename` & `topic_id`; `DocumentStatus` lacks `UPLOADED` (ingestion transitions `uploaded` → `processing` → `ready`/`failed`). |
| **`document_chunks`** | `org_id`, `course_id`, `document_id`, `embedding vector(1536)`, `tsv` | **No `org_id`!** Adds `id`, `heading`, `tsv GENERATED ALWAYS AS (to_tsvector('english', content)) STORED`, HNSW cosine index, `UNIQUE (document_id, chunk_index)`, `UNIQUE (id, course_id)` | **OUTDATED SQL:** `app/ai/retrieval/repository.py` filters `d.org_id = dc.org_id` and `dc.org_id = :org_id` — **will error on `01_schema.sql`**. Also requires `embedding` dim `1536` (vs local Ollama `768`). |
| **`questions` & `question_sources`** | `source_chunk_ids uuid[]` | Normalized **`question_sources(question_id, chunk_id)`** replaces `uuid[]`; `questions` has `options jsonb`, `correct_index`, `accepted_answers jsonb`, `explanation`, `difficulty`, `points`, `embedding vector(1536)`, strict shape `CHECK`. No `org_id`. | `QuizRepository.save_quiz()` maps AI `source_chunk_ids` into `question_sources` rows and `difficulty`/`points`/`position`. |
| **`assignments`, `assignment_criteria`, `submissions`, `submission_scores`** | `marking_guide jsonb` | Normalized **`assignment_criteria(id, assignment_id, position, name, description, max_marks)`** and **`submission_scores(submission_id, assignment_id, criterion_id, ai_score, ai_justification, final_score, comment)`**. `submissions` keeps `ai_grade jsonb`, `status IN ('submitted','ai_graded','graded')`, `is_late`. | `CriterionEvaluation` uses `criterion_name`; backend maps to `criterion_id` (or requests `criterion_id` be passed through). |
| **`tutor_conversations`, `tutor_messages`, `tutor_message_citations`** | `citations jsonb` on `tutor_messages` | Normalized **`tutor_message_citations(message_id, rank, chunk_id, snippet)`**! `tutor_messages` adds **`grounded boolean`**, **`guardrail_flags jsonb`**, **`input_tokens`**, **`output_tokens`**. **No `summary` column** on `tutor_conversations`. | **Outdated contract notes:** `citations_as_json()` outputs `{chunk_id, document, page}` (missing `rank`, `snippet`). Backend must either derive `snippet` from chunk content or request AI pass it, and decide where/whether conversation summary is stored. |
| **`usage_events`** | `org_id`, 4 `kind` values | **No `org_id`!** Has `user_id`, `course_id`, `job_id`, `kind IN ('embedding','tutor','quiz_generation','assignment_generation','grading','evaluation','rerank')`, `input_tokens`, `output_tokens`, `cost_usd`, `latency_ms`. | AI `caller` strings (`quiz_judge`, `tutor_grounding`, `retrieval_reranker`, `live_smoke_*`) must be mapped by the backend sink to the 7 allowed `kind` values. |
| **`ai_jobs`, `eval_cases`, `evaluation_runs`, `evaluation_results`** | `evaluation_runs` only | Adds `ai_jobs.type='evaluation'`, `attempts`, `max_attempts`, `run_after`, `locked_by`, `locked_at`; adds **`evaluation_results(run_id, case_id, answer, contexts, metrics, error)`** for per-case drill-down. | AI evaluation harness should be called per case by B3's evaluation worker. |

---

## 3. Decisions Required Before Updating Security/SQL Boundaries

1. **Confirm single-organisation architecture:** Confirm whether `01_schema.sql` v2 replaces the multi-tenant `org_id` guides. Only after confirmation should `org_id` be removed from `ChunkRepository` SQL and/or made optional across `app/ai/` interfaces.
2. **Conversation summary storage:** Decide whether to add a `summary` column to `tutor_conversations` or compute summaries transiently (since `01_schema.sql` omits it).
3. **Citation snippet ownership:** Decide whether the backend populates `tutor_message_citations.snippet` from `document_chunks.content` at save time or asks AI to return `snippet` + `rank` directly.
4. **`usage_events.kind` mapping:** Confirm how AI `caller` labels (`quiz_judge`, `tutor_grounding`, `retrieval_reranker`) map onto the 7 allowed `CHECK` values in `01_schema.sql`.
5. **Document `embedding` dimension:** Confirm `EMBEDDING_MODEL` for production (`text-embedding-3-small` → `1536`, matching `vector(1536)`).
6. **Upload-time prompt-injection check:** AI Team Guide p.8 recommends rules + one small-model check on uploads; currently rules run at retrieval/tutor/assignment time. Confirm whether ingestion should also flag/reject suspicious chunks during upload.
7. **Stretch MCP server:** Confirm whether MCP is deferred until Must/Should features and backend auth are integrated.
8. **Assignment grading consistency test:** AI Team Guide p.7 expects repeated grading of the same submission to differ by `<= 1` mark per task; wire this into QA/live eval once Azure OpenAI `gpt-4o-mini` credentials are available.
