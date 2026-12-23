# Large-Scale Quiz Generation Readiness (`full-integration`)

**Date:** 2026-12-23
**Branch:** `full-integration`
**Baseline Commit:** `8a8e01a` (`355 passed, 1 skipped`)
**Current Automated Result:** **`366 passed, 1 skipped in 7.83s`** (PostgreSQL `ai_learning_test` + `compileall` + `pip check` clean)
**Models (unchanged):** `gemma3:4b` (chat/judge), `qwen3-embedding:4b` (`1536` dims) on local Ollama CPU (~10 GB RAM, 2 cores). Provider independence preserved for Azure OpenAI, OpenAI, and Anthropic.

---

## 1. Root Causes & Implemented Fixes

| Root Cause Observed in Previous Live Runs | Fix Implemented |
|---|---|
| **UUID hallucination (`Unknown source chunk`)** — small models dropped/corrupted 36-char UUIDs in generation & repair | Added request-scoped [`app/ai/quiz/refs.py`](../app/ai/quiz/refs.py) mapping `S1..SN` → chunk UUIDs and `T1..TN` → topic UUIDs, with compact LLM schemas (`CompactMCQQuestion`, `CompactFillBlankQuestion`). Deterministically resolves back to canonical UUIDs, rejects unknown refs and cross-topic mismatches, and never fabricates sources. Applied to generation, repair, and `regenerate_question()`. |
| **Short/missing batch counts** — 4 MCQs requested, only 2 returned | Added exact-length compact schemas (`min_length=n, max_length=n`) and `_generate_exact_batch()` in `nodes.py`: preserves valid resolved items, trims excess deterministically, retries **only** the missing deficit (`max_missing_retries=2`), and never duplicates questions. |
| **Duplicate judge indices & fallback storms** — raw global indices confused small models | `_judge_sub_batch()` in `quality.py` now numbers each batch locally (`1..N`, mapped back unambiguously to original indices). Rejects duplicate/unexpected indices, retains unambiguous valid verdicts, and runs bounded individual fallback only for missing/ambiguous items. |
| **Repeated judging & embedding on repair** — accepted questions re-judged/re-embedded on every loop | Added request-scoped `SemanticVerdictCache` and `EmbeddingCache` in [`app/ai/quiz/cache.py`](../app/ai/quiz/cache.py). Verdict cache keys cover canonical question text, options, `correct_index`, `accepted_answers`, explanation, sorted cited chunk IDs + contents, language, judge ID, and validation version. |
| **Full-corpus & full-JSON prompt bloat** — every small batch and repair sent all chunks + all accepted questions | Added rotating topic-diverse `select_batch_chunks()`, `_select_repair_chunks()` (cited chunk + same-topic chunks first), and concise one-line `make_concept_fingerprint()` summaries for duplicate avoidance. |
| **No partial diagnostics on failure/timeout** | Upgraded `tests/ai/integration/live_30_question_benchmark.py` with live progress lines, full `QuizMetrics`, and guaranteed diagnostic JSON output on pass, failure, or timeout (never persists invalid quizzes to the DB). |

---

## 2. Files Changed

- **New:**
  - `app/ai/quiz/refs.py` — `QuizReferenceMap`, compact schemas, exact-length schema builder, `SourceResolutionError`
  - `app/ai/quiz/cache.py` — `SemanticVerdictCache`, `EmbeddingCache`, `QuizMetrics`
  - `tests/ai/test_large_scale_optimization.py` — 11 focused deterministic regression tests
  - `docs/large-scale-quiz-readiness.md` — this report
- **Updated:**
  - `app/ai/quiz/prompts.py` — short ref formatting, `select_batch_chunks()`, concise concept fingerprints
  - `app/ai/quiz/quality.py` — `make_concept_fingerprint()`, compact local judge indices (`1..N` → original index)
  - `app/ai/quiz/llm_adapter.py` — tracks `prompt_tokens`, `completion_tokens`, `generation_calls`, `embedding_calls`
  - `app/ai/quiz/state.py` — optional `ref_map`, `verdict_cache`, `embedding_cache`, `metrics`
  - `app/ai/quiz/nodes.py` — exact per-batch count recovery, incremental repair, focused repair chunks, cache integration
  - `app/ai/quiz/graph.py` — forwards `use_short_refs` and `max_chunks_per_batch`
  - `app/ai/quiz/pipeline.py` — automatically enables `use_short_refs=True` for `QuizLLMAdapter`, creates request-scoped caches, supports `regenerate_question()` with short refs
  - `tests/ai/integration/live_30_question_benchmark.py` — progress reporting, `--max-chunks-per-batch`, metrics & failure diagnostics
  - `tests/ai/quiz/test_bug_regressions.py` — updated monkeypatch payload to compact `topic_ref`/`source_refs`
  - `tests/ai/test_large_scale_quiz.py` — updated judge tests for local `1..N` indices and content-keyed fake embeddings
  - `tests/ai/test_quality_improvements.py` — updated judge batch test for local `1..N` indices

> No backend routes, migrations, database models, authentication, CORS, frontend contracts, or `org_id` architecture were modified.

---

## 3. Before / After Model Call Analysis (30 Questions: 20 MCQ + 10 Fill-Blank)

| Aspect | Before (`8a8e01a`) | After (this commit) |
|---|---|---|
| Generation calls (ideal, no retries) | 11 (7 MCQ + 4 FB, `batch_size=3`) | 11 (7 MCQ + 4 FB, `batch_size=3`) |
| Context per generation batch | Full 10-chunk corpus w/ 36-char UUIDs | Rotating 4-chunk diverse subset w/ `S1..S4` / `T1..T4` |
| Missing-question recovery | Pushed whole deficit to end-of-quiz `repair_node` | Handled per-batch immediately (requests only missing `N - got`) |
| Repair prompt payload | Full corpus + full JSON of all accepted questions | Focused ≤4 chunks (cited + same-topic) + concise 1-line fingerprints |
| Semantic judge calls on repair pass | Re-judged **all** 30 questions | Re-judges **only** modified/new questions (`SemanticVerdictCache` hits on unchanged items) |
| Embedding calls on repair pass | Re-embedded **all** 30 questions | Embeds **only** new/changed question texts (`EmbeddingCache` hits on unchanged items) |
| Judge batch index stability | Global indices (`0..29`, `10..12`) | Compact local indices (`1..N`) mapped cleanly to originals |

*Expected (unmeasured on live CPU until run manually):* substantially fewer source-resolution rejections, smaller prompt tokens per batch, and much faster repair iterations because accepted questions hit both verdict and embedding caches.

---

## 4. Actual Deterministic Verification Results

Executed inside `ai-dev` against PostgreSQL `ai-postgres-test` (`ai_learning_test`):
- `python -m compileall -q app`: **Passed**
- `python -m pip check`: **Passed** (`No broken requirements found.`)
- `pytest tests/ -q -rs`: **`366 passed, 1 skipped in 7.83s`**
  - Skipped: `tests/tutor/test_llm_connection.py:90` (opt-in real LLM test)
- `git diff --check`: **Passed**

---

## 5. Exact Live Verification Commands (Run Manually)

> **Important:** The commands below are **in-memory AI pipeline benchmarks** (`FakeQuizRepository`) — they validate real Ollama inference, short-ref resolution, semantic judging, caching, and metrics **without** persisting to PostgreSQL. They were **not** executed automatically.

### Stage A — 6 questions (4 MCQs + 2 fill blanks)
```bash
docker exec \
  -e LLM_PROVIDER=ollama \
  -e OLLAMA_HOST=http://ai-ollama:11434 \
  -e CHAT_MODEL=gemma3:4b \
  -e JUDGE_MODEL=gemma3:4b \
  -e EMBEDDING_MODEL=qwen3-embedding:4b \
  -e OLLAMA_EMBEDDING_DIMENSIONS=1536 \
  -e REQUEST_TIMEOUT_SECONDS=300 \
  ai-dev python -m tests.ai.integration.live_30_question_benchmark \
  --mcq-count 4 --fill-blank-count 2 \
  --batch-size 2 --judge-batch-size 2 --max-chunks-per-batch 4 \
  --timeout 1200 --output /tmp/quiz_6_report.json
```

### Stage B — 15 questions (10 MCQs + 5 fill blanks)
```bash
docker exec \
  -e LLM_PROVIDER=ollama \
  -e OLLAMA_HOST=http://ai-ollama:11434 \
  -e CHAT_MODEL=gemma3:4b \
  -e JUDGE_MODEL=gemma3:4b \
  -e EMBEDDING_MODEL=qwen3-embedding:4b \
  -e OLLAMA_EMBEDDING_DIMENSIONS=1536 \
  -e REQUEST_TIMEOUT_SECONDS=300 \
  ai-dev python -m tests.ai.integration.live_30_question_benchmark \
  --mcq-count 10 --fill-blank-count 5 \
  --batch-size 3 --judge-batch-size 2 --max-chunks-per-batch 4 \
  --timeout 3000 --output /tmp/quiz_15_report.json
```

### Stage C — 30 questions (20 MCQs + 10 fill blanks)
```bash
docker exec \
  -e LLM_PROVIDER=ollama \
  -e OLLAMA_HOST=http://ai-ollama:11434 \
  -e CHAT_MODEL=gemma3:4b \
  -e JUDGE_MODEL=gemma3:4b \
  -e EMBEDDING_MODEL=qwen3-embedding:4b \
  -e OLLAMA_EMBEDDING_DIMENSIONS=1536 \
  -e REQUEST_TIMEOUT_SECONDS=300 \
  ai-dev python -m tests.ai.integration.live_30_question_benchmark \
  --mcq-count 20 --fill-blank-count 10 \
  --batch-size 3 --judge-batch-size 2 --max-chunks-per-batch 4 \
  --timeout 5400 --output /tmp/quiz_30_report.json
```

### Later Real PostgreSQL End-to-End Persistence Test
Distinct from the in-memory benchmarks above, verify real FastAPI + worker + pgvector persistence on an isolated `*_live` database using:
```bash
docker exec \
  -e RUN_LIVE_POSTGRES_TESTS=1 \
  -e DATABASE_URL=postgresql+asyncpg://ai_test:ai_test_local@ai-postgres-test:5432/ai_learning_live \
  -e JWT_SECRET=<at-least-32-chars-random-secret> \
  -e LLM_PROVIDER=ollama \
  -e OLLAMA_HOST=http://ai-ollama:11434 \
  -e CHAT_MODEL=gemma3:4b \
  -e JUDGE_MODEL=gemma3:4b \
  -e EMBEDDING_MODEL=qwen3-embedding:4b \
  -e OLLAMA_EMBEDDING_DIMENSIONS=1536 \
  ai-dev python -m tests.ai.integration.run_live_postgres_suite --steps ingestion quiz
```

---

## 6. Remaining Limitations & Honest Status

- **Live Ollama benchmarks (Stages A, B, C) have not yet been re-run** after these optimizations. Do not treat the 30-question live generation as verified until Stage C completes with `status: "passed"`.
- CPU inference latency with `gemma3:4b` (2 cores, ~10 GB RAM) remains a hardware constraint; `--judge-batch-size 2` is recommended on CPU to keep judge responses well below the 1024-token ceiling.
- All automated checks pass cleanly (`366 passed, 1 skipped`).
