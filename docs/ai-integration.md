# AI Layer Integration Guide

## 1. Architecture & Directory Structure

All AI functionality lives under `app/ai/` as part of the modular monolith. There are no separate microservices, and `app/ai/llm/` is the **single** provider integration layer.

```text
app/ai/
├── contracts/       # Shared boundary helpers (UUID parsing, embedding dim checks)
├── llm/             # Shared LLM client (chat, chat_stream, embed, usage sink, config)
│   └── adapters/    # Azure OpenAI (prod default), Ollama (local dev), stubs (OpenAI/Anthropic)
├── ingestion/       # Parsing (PDF/DOCX/TXT/MD), cleaning, chunking, embedding, repo protocols
├── retrieval/       # HybridRetriever, RRF fusion, optional LLM reranker, SQL & topic adapters
├── quiz/            # LangGraph quiz generation, typed schemas, quality/duplicate checks, repair
├── tutor/           # LangGraph AI tutor, memory window/summary, citations, grounding, events
├── assignments/     # Topic-grounded assignment generation & rubric-based evaluation
├── guardrails/      # Shared baseline text sanitization, PII masking, prompt-injection checks
└── evaluation/      # Deterministic evaluators, RAGAS target constants, synthetic dataset
```

## 2. Data Flow

```text
Document -> ingestion.ingest_document() -> DocumentRepository + ChunkRepository
                                                │
                 ┌──────────────────────────────┼──────────────────────────────┐
                 ▼                              ▼                              ▼
    retrieval.HybridRetriever        retrieval.TopicRetrieverAdapter   retrieval.TopicRetrieverAdapter
    (+ HybridTutorRetrieverAdapter)   (genuine document->topic map)     (genuine document->topic map)
                 │                              │                              │
                 ▼                              ▼                              ▼
         tutor.run_tutor()              quiz.generate_quiz()      assignments.generate_assignment()
         tutor.stream_tutor()           (draft only)              assignments.evaluate_assignment_submission()
```

All model calls route through `app/ai/llm` (`chat`, `chat_stream`, `embed`) with `caller` and `org_id` attribution.

## 3. Module Responsibilities & Public Entry Points

| Module | Entry Points |
|---|---|
| `app.ai.contracts.common` | `parse_uuid()`, `to_uuid_str()`, `validate_embedding_dimensions()` |
| `app.ai.llm` | `chat()`, `chat_stream()`, `embed()`, `set_usage_sink()`, `ChatMessage`, `ChatResult`, `EmbeddingResult`, `UsageRecord` |
| `app.ai.ingestion` | `ingest_document()`, `ParsingError`, `DocumentForIngestion`, `DocumentRepository`, `ChunkRepository`, `DocumentStatus`, `EmbeddedChunk`, `IngestResult` |
| `app.ai.retrieval` | `HybridRetriever`, `RetrievalPipeline`, `run_retrieval_pipeline()`, `ChunkRepository`, `LLMModuleEmbeddingAdapter`, `LLMModuleJudgeAdapter`, `HybridTutorRetrieverAdapter`, `TopicRetrieverAdapter`, `reciprocal_rank_fusion()`, `LLMJudgeReranker` |
| `app.ai.quiz` | `generate_quiz()`, `QuizLLMAdapter`, `select_quiz_schema()`, `GeneratedMCQQuiz`, `GeneratedFillBlankQuiz`, `GeneratedQuiz`, `LLMModuleQuizJudge` |
| `app.ai.tutor` | `run_tutor()`, `stream_tutor()`, `build_tutor_graph()`, `make_llm()`, `make_grounding_checker()`, `make_stream_llm()`, `NOT_FOUND_MESSAGE`, `MAX_RECENT_MESSAGES` (6) |
| `app.ai.assignments` | `generate_assignment()`, `evaluate_assignment_submission()`, `AssignmentLLMAdapter`, `validate_assignment()`, `validate_assignment_evaluation()` |
| `app.ai.guardrails` | `detect_prompt_injection()`, `detect_abusive_input()`, `mask_pii()`, `sanitize_user_input()`, `PIIMaskingSanitizer` |
| `app.ai.evaluation` | `evaluate_quiz_outputs()`, `evaluate_tutor_outputs()`, `evaluate_assignment_outputs()`, `check_ragas_availability()`, `RAGAS_TARGETS`, `SYNTHETIC_COURSE_TEXT` |

## 4. Source Branch Integration Status

All AI source branches are reachable from local `ai-integration`:

| Branch | Status | Notes |
|---|---|---|
| `origin/ai` | Integrated (ancestor) | Base repo foundation (`7c5675b`) |
| `origin/ai-soujanya` | Integrated (ancestor) | Shared LLM & ingestion (`9f0a657`) |
| `origin/ai-tarush` | Integrated (ancestor) | Quiz schemas, quality checks, LangGraph pipeline (`551b059`) |
| `origin/ai-mangal` | Merged (`7c37c0b`) | Hybrid retrieval, RRF fusion, reranker, tests (`1b5ec8f`) |
| `origin/ai-pranav` | Merged (`8428fd7`) | Tutor LLM adapter & connection tests (`6717aa7`) |

Safety checkpoint created before integration: `safety/pre-ai-integration-20261221` (`af27965`).

## 5. Runtime Configuration & Environment Variables

See `.env.example` (placeholders only, no secrets):

- **Provider selection:** `LLM_PROVIDER` (`azure_openai` default, or `ollama`), `CHAT_MODEL`, `JUDGE_MODEL`, `EMBEDDING_MODEL`, `REQUEST_TIMEOUT_SECONDS` (default `120.0`).
- **Azure OpenAI:** `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION`, `AZURE_OPENAI_CHAT_DEPLOYMENT`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`.
- **Ollama (local dev):**
  ```env
  LLM_PROVIDER=ollama
  OLLAMA_HOST=http://ai-ollama:11434
  CHAT_MODEL=qwen2.5:1.5b
  EMBEDDING_MODEL=nomic-embed-text
  ```
- **Ingestion/Retrieval defaults:** `CHUNK_TOKENS=800`, `CHUNK_OVERLAP=120`, `RETRIEVE_TOP_K=20`, `CONTEXT_TOP_N=5`, `RRF_K=60`.
  - Mode-specific thresholds in `RetrievalSettings`: `min_rrf_score=0.01`, `min_dense_score=0.25`, `min_keyword_score=0.01`, `rerank_top_n=10`.
- **Embedding dimensions:** Local `nomic-embed-text` produces **768** dims; documented production `text-embedding-3-small` produces **1536** dims. Never mix, pad, or truncate incompatible embeddings.

## 6. Installation & Local Docker Usage

### Fresh Python 3.12 installation

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip check
```

### Existing Docker containers

- `ai-dev` (`python:3.12-slim`) mounts the repository at `/workspace`.
- `ai-ollama` serves `qwen2.5:1.5b` and `nomic-embed-text:latest` on the Docker network at `http://ai-ollama:11434`.

```bash
docker start ai-dev ai-ollama
docker exec ai-dev python -m compileall -q app/ai
docker exec ai-dev python -m pytest tests/ -q -rs
```

## 7. Known Limitations

1. **Tutor streaming vs. grounding:** `run_tutor()` / `stream_tutor()` deliver **buffered, validated** events (`delivery_mode="buffered_validated"`) so grounding and citation checks complete before text reaches the learner. True provider streaming exists in `app.ai.llm.chat_stream()` / `make_stream_llm()` but bypasses pre-response grounding checks; first-token latency targets are **not** measured or met in buffered mode.
2. **Small local model (`qwen2.5:1.5b`):** Lightweight CPU dev model; expect slower latency, occasional schema/grounding retries, and weaker reasoning compared to production `gpt-4o-mini`. Use `split_mixed_batches=True` in `generate_quiz()` when generating mixed MCQ + fill-in-the-blank quizzes with small models.
3. **Rule-based guardrails:** `app/ai/guardrails/text.py` provides baseline heuristic checks only — not foolproof against adversarial prompt injection.
4. **PostgreSQL keyword search:** `ChunkRepository.keyword_search()` uses PostgreSQL `ts_rank_cd` with `plainto_tsquery('english', :query)`, **not** true BM25.
5. **MCP:** No MCP requirements or specifications exist in the repository. MCP is **not implemented** and **not required** for the current workflows.
6. **RAGAS evaluation:** `ragas` is not installed by default and no judge evaluation dataset has been finalized; RAGAS metrics remain `not_measured` until opt-in execution (`RUN_EVAL_LLM=1`).
7. **Provider stubs:** `OpenAIAdapter` and `AnthropicAdapter` in `app/ai/llm/adapters/stubs.py` intentionally raise `NotImplementedError`; Azure OpenAI and Ollama are the implemented providers.
8. **Assignment business rules:** The backend must supply rubric criteria, grading weights, final grade approval workflow, and submission persistence — the AI layer does not invent grading weights or database columns.
9. **In-memory repositories:** `FakeDocumentRepository`, `FakeChunkRepository`, `FakeQuizRepository`, `InMemoryChunkRepository`, `InMemoryTopicChunkRepository`, and `InMemoryTopicRetriever` are strictly for local/automated testing — not production persistence.
