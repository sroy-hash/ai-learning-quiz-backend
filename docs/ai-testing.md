# AI Testing & Evaluation Guide

## 1. Environments

### Deterministic suite (`pytest`)
- Runs inside `ai-dev` (`python:3.12-slim`) with **no** network or live LLM calls.
- Dependencies installed from `requirements.txt` (`pip check` clean).
- Pytest configuration lives in `pyproject.toml`:
  ```toml
  [tool.pytest.ini_options]
  pythonpath = ["."]
  asyncio_default_fixture_loop_scope = "function"
  ```

### Live Ollama smoke tests (opt-in)
- Requires `ai-ollama` reachable from `ai-dev` at `http://ai-ollama:11434`.
- Models used (pre-installed; no auto-download):
  - `CHAT_MODEL=qwen2.5:1.5b`
  - `EMBEDDING_MODEL=nomic-embed-text` (**768** dimensions; production DB expects **1536** for `text-embedding-3-small`)
- `OLLAMA_NUM_PREDICT` caps output tokens (default `1024`) to prevent small-model runaway generation loops.

## 2. Commands

### Deterministic tests & syntax compile
```bash
docker exec ai-dev python -m compileall -q app/ai
docker exec ai-dev python -m pytest tests/ -q -rs
```

### Opt-in live LLM round-trip pytest
```bash
docker exec -e RUN_REAL_LLM_TESTS=1 \
            -e LLM_PROVIDER=ollama \
            -e OLLAMA_HOST=http://ai-ollama:11434 \
            -e CHAT_MODEL=qwen2.5:1.5b \
            -e EMBEDDING_MODEL=nomic-embed-text \
            ai-dev python -m pytest tests/tutor/test_llm_connection.py -q -rs
```

### Opt-in provider-independent live smoke suite (Ollama OR Azure OpenAI)
```bash
# Local Ollama
docker exec -e LLM_PROVIDER=ollama \
            -e OLLAMA_HOST=http://ai-ollama:11434 \
            -e CHAT_MODEL=qwen2.5:1.5b \
            -e EMBEDDING_MODEL=nomic-embed-text \
            -e OLLAMA_NUM_PREDICT=1024 \
            ai-dev python -u -m tests.ai.integration.live_provider_smoke

# Azure OpenAI (exits 2 [BLOCKED] if required env vars are absent)
docker exec -e LLM_PROVIDER=azure_openai \
            -e CHAT_MODEL=gpt-4o-mini \
            -e EMBEDDING_MODEL=text-embedding-3-small \
            -e AZURE_OPENAI_ENDPOINT=... \
            -e AZURE_OPENAI_API_KEY=... \
            -e AZURE_OPENAI_CHAT_DEPLOYMENT=... \
            -e AZURE_OPENAI_EMBEDDING_DEPLOYMENT=... \
            ai-dev python -u -m tests.ai.integration.live_provider_smoke
```

### Opt-in live Ollama smoke suite (unbuffered)
```bash
docker exec -e LLM_PROVIDER=ollama \
            -e OLLAMA_HOST=http://ai-ollama:11434 \
            -e CHAT_MODEL=qwen2.5:1.5b \
            -e EMBEDDING_MODEL=nomic-embed-text \
            -e OLLAMA_NUM_PREDICT=1024 \
            -e LIVE_CASE_TIMEOUT_SECONDS=120 \
            ai-dev python -u -m tests.ai.integration.live_ollama_smoke
```

### Evaluation checks
Deterministic evaluators live in `app.ai.evaluation`:
- `evaluate_quiz_outputs(cases)`
- `evaluate_tutor_outputs(cases)`
- `evaluate_assignment_outputs(cases)`
- `check_ragas_availability()` (returns `(False, ...)` unless `RUN_EVAL_LLM=1` and `ragas` is installed)

Documented RAGAS targets:
- Faithfulness >= `0.85`
- Answer relevancy >= `0.85`
- Context precision >= `0.70`
- Context recall >= `0.70`

**Status:** Model-dependent RAGAS scores and semantic answer correctness are **not measured** (the `ragas` package and a finalized benchmark dataset/judge model are not configured in this environment).

## 3. Latest Actual Test Results (2026-12-21)

### Deterministic Suite (`ai-dev`, Python 3.12.16)
- `python -m compileall -q app/ai`: **PASS**
- `python -m pytest tests/ -q -rs`: **158 passed, 1 skipped** (0 failed, 0 warnings)
- Skipped test explanation:
  - `tests/tutor/test_llm_connection.py:90` — `"Calls the real model. Run manually with RUN_REAL_LLM_TESTS=1."` (intentional opt-in live test).
- Includes `tests/ai/test_azure_openai_adapter.py` (all 9 updated structured output schemas + truncation/JSON errors + `embed()` + `chat_stream()`) and `tests/ai/quiz/test_bug_regressions.py` (default semantic validation, `save_node` guard, language drift rejection).

### Live Ollama Smoke Suite (`qwen2.5:1.5b` + `nomic-embed-text`, CPU, `OLLAMA_NUM_PREDICT=768`, `LIVE_CASE_TIMEOUT_SECONDS=120`)

| # | Scenario | Result | Time | Notes / Quality Observation |
|---|---|---|---|---|
| 1 | Ingestion with real embeddings | **PASS** | 0.9s | `status=ready`, `chunks=2`, `embedding_dim=768` |
| 2 | Hybrid retrieval with real embeddings | **PASS** | 0.0s | `hits=2`, `top_score=0.032787`, `doc=python_basics.txt` |
| 3 | Shared LLM `chat_stream` | **PASS** | 2.9s | Streamed `'pong'` directly from provider |
| 4 | Generate 1 MCQ | **PASS** | 28.7s | Structurally and semantically correct (`"def"`, index 0) |
| 5 | Generate 3 MCQs | **PASS (structural) / semantic issue** | 63.9s | Q1 (`def`) and Q2 (`return`) correct; **Q3 asked about `import` with explanation `'import'` but set `correct_index=2` (`"class"`) instead of `3`** — shows JSON validation does not guarantee semantic correctness on `qwen2.5:1.5b` |
| 6 | Generate 3 fill-in-the-blank | **FAIL** | 120.0s | `TimeoutError` under 120s CPU limit (likely repair retries) |
| 7 | Mixed quiz (`2 MCQ + 1 fill_blank`, `split_mixed_batches=True`) | **PASS** | 62.5s | All 3 structurally and semantically correct (`def`, `return`, fill-blank `_____` -> `["def"]`) |
| 8 | Grounded tutor question (lists vs tuples) | **WARN** | 14.8s | `qwen2.5:1.5b` grounding judge rejected its own answer twice; fell back cleanly to `NOT_FOUND_MESSAGE` after 1 retry with exact event order `["token", "citations", "done"]` |
| 9 | Tutor follow-up question | **PASS** | 14.4s | Rewrote query to `"Which keyword returns a value from a function?"`, answered `"The return keyword sends a value back from a function [1]."`, valid citation to `python_basics.txt` p.1, `grounding_ok=true` |
| 10 | Reject unsupported question (FIFA World Cup) | **PASS** | 5.4s | Exact `NOT_FOUND_MESSAGE`, `citations=[]` |
| 11 | Assignment generation | **FAIL** | 69.7s | `JSONDecodeError` (unterminated string truncated at `OLLAMA_NUM_PREDICT=768`) |
| 12 | Assignment evaluation | **NOT RUN** | — | Skipped because case 11 failed to produce a valid assignment |

### Live Bug-Fix Verification (`qwen2.5:1.5b` + `nomic-embed-text`, CPU, `OLLAMA_NUM_PREDICT=1024`, `--timeout 150`)

Ran targeted rerun after fixes (`--cases 8_tutor_grounded 11_assignment_generation 12_assignment_evaluation 7_mixed_quiz_split_batches 6_three_fill_blanks 5_three_mcqs`):

| Case | Result | Time | Root Cause / Verified Behavior |
|---|---|---|---|
| `5_three_mcqs` | **FAIL (factual +1 index shift)** | 44.6s | Structurally valid JSON, but `qwen2.5:1.5b` shifted `correct_index` by **+1** on Q2 (`return` → idx 2 `"loads a module"`, expected 1 `"sends a value back"`) and Q3 (`class` → idx 3 `"iterates over a sequence"`, expected 2 `"defines a class"`). Deterministic `validate_mcq_explanation_consistency()` was upgraded to catch unquoted multi-word option mismatches (like Q2), and `LLMModuleQuizJudge` is wired into `validate_node` for semantic checks. |
| `6_three_fill_blanks` | **FAIL (timeout)** | 150.0s | Even with fill-blank-only prompt (zero MCQ rules), `qwen2.5:1.5b` under-generated (`received 1` of `3`) and omitted `_____` (`found 0`), exhausting 150s CPU budget across repair retries (`23–32s` per call). Validation stayed strict (no auto-inserted blanks). |
| `7_mixed_quiz_split_batches` | **FAIL (timeout)** | 150.0s | MCQ batch succeeded (`34.8s`); fill-blank batch omitted `_____` (`15.1s`); repair call #1 generated `934` completion tokens (`96.6s`) exceeding the remaining budget. |
| `8_tutor_grounded` | **PASS** | 53.0s | **BUG 4 FIXED.** Root cause was missing `[n]` citations (not the grounding judge). After adding inline citation example and valid source IDs in regeneration feedback, attempt 1 cited `[1] [2]`, passed grounding (`supported=True`), and emitted `["token", "citations", "done"]`. |
| `11_assignment_generation` | **FAIL (timeout)** | 150.0s | Root cause of original `JSONDecodeError` was token truncation (`done_reason='length', eval_count=1024, num_predict=1024`), now caught cleanly in `OllamaAdapter.chat()`. Even with compact `AssignmentDraft` staged schema, nested JSON generation on CPU with `qwen2.5:1.5b` exceeded 150s. |
| `12_assignment_evaluation` | **PASS** | 17.1s / 107.4s | **2-for-2 live PASS** (independent fixture): `10.0 / 10.0`, exact rubric match, clear rationale. |

### Honest `qwen2.5:1.5b` Findings & Recommendation
1. **Consistent off-by-one `correct_index`:** Observed across multiple runs (`import`: `2` vs `3`; `return`: `2` vs `1`; `class`: `3` vs `2`) even with explicit `0=options[0]...` prompt rules. **Recommended alternative:** Azure OpenAI `gpt-4o-mini` (already documented default) or, for local development, a stronger 7B–8B model (e.g., `qwen2.5:7b-instruct` or `llama3.1:8b`) after user approval.
2. **Cloze placeholder non-compliance:** `qwen2.5:1.5b` frequently omits `_____` even under strict type-specific prompts and repairs (`found 0`). Never weaken validation or auto-insert blanks.
3. **CPU latency & runaway generation:** Small-model JSON generation on CPU runs `~10 t/s` with occasional `900+` token repair loops. `OLLAMA_NUM_PREDICT` (default `1024`) and explicit `done_reason='length'` detection prevent silent truncation and hung Ollama slots.
4. **Prior runaway loop discovered:** Without `num_predict`, an earlier cancelled Ollama generation ran past 8,100 tokens blocking slot 0 until container restart.
5. **Language drift on small model:** On one `4_one_mcq` rerun (`44.8s`), `qwen2.5:1.5b` emitted a valid question in Chinese for English source material (options remained English, `correct_index=0` correct).
