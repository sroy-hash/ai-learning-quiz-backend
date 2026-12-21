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
- `python -m pytest tests/ -q -rs`: **137 passed, 1 skipped** (0 failed, 0 warnings)
- Skipped test explanation:
  - `tests/tutor/test_llm_connection.py:90` — `"Calls the real model. Run manually with RUN_REAL_LLM_TESTS=1."` (intentional opt-in live test).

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

### Honest `qwen2.5:1.5b` Findings
1. **Off-by-one `correct_index`:** Even when explanation text names the right option, the small model can pick the wrong integer index. Use `LLMModuleQuizJudge` with a stronger model (e.g., `gpt-4o-mini`) in production/staging.
2. **Self-judging false negatives:** Using `qwen2.5:1.5b` as its own grounding checker caused a valid list/tuple answer to fall back to `NOT_FOUND_MESSAGE`.
3. **CPU latency & output truncation:** Multi-question generation and assignments require generous timeouts and `OLLAMA_NUM_PREDICT >= 1024` (or a larger/faster model).
4. **Prior runaway loop discovered:** Without `num_predict`, an earlier cancelled Ollama generation ran past 8,100 tokens blocking slot 0 until container restart.
