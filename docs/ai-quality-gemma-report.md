# AI Quality Improvements & Live Verification (`gemma3:4b`)

Branch: `full-integration` (no `org_id`, `course_id` isolation preserved, no migration changes)
Local models: Chat `gemma3:4b`, Judge `gemma3:4b`, Embeddings `nomic-embed-text` (768d)

## Root Causes & Implemented Fixes

1. **Tutor follow-up grounding (`app/ai/tutor/nodes.py`, `app/ai/tutor/prompts.py`, `app/ai/tutor/dependencies.py`)**
   - **Root cause (confirmed via live token/diagnostic trace):** In `9_tutor_followup`, Gemma generated `"The return keyword sends a value back from a function [1]."` — citing **chunk `[1]`** (lists/tuples, 213 judge tokens) instead of **chunk `[2]`** (`def`/`return`). The grounding judge was right to return `supported=False`, and regeneration never told the generator which `[n]` citation failed or to check the other sources. Also, the grounding judge received only the raw follow-up without the resolved standalone query intent.
   - **Fixes:** Passed `(Standalone query: <rewritten>)` to `grounding_checker`; clarified that faithful paraphrases of `<course_material>` are `supported=true`; strengthened `SYSTEM_PROMPT` to match each sentence to its exact `<source id="N">`; and added wrong-citation feedback in `generate_node()` naming the failing `[n]` and pointing to the other `<source>` IDs.

2. **Fill-in-the-blank answer consistency (`app/ai/quiz/quality.py`, `app/ai/quiz/prompts.py`)**
   - **Root cause:** Small models occasionally emitted `"enclosed in _____ brackets"` with `accepted_answers=["[]"]`.
   - **Fixes:** Added deterministic `validate_fill_blank_substitution()` (called inside `validate_question_quality()`) rejecting bracket symbols (`[]`, `()`, `{}`, `<>`) before bracket/brace/paren nouns and rejecting answers that repeat adjacent words; tightened `_FILL_BLANK_RULES` and `LLMModuleQuizJudge` prompts to substitute every accepted answer directly into `_____`.

3. **Conceptual duplicate detection (`app/ai/quiz/quality.py`, `app/ai/quiz/nodes.py`)**
   - **Root cause:** `detect_duplicate_questions()` compared only surface `question.text` embeddings at `>= 0.90`, missing MCQ vs fill-blank pairs testing the exact same fact and answer (e.g., `def`).
   - **Fixes:** Added `build_question_concept_text()`, light token stemming (`_stem_token()`), and `detect_conceptual_duplicates()` combining stem similarity (`>= 0.90`), concept (`stem + answer`) embedding similarity (`>= 0.84`), and deterministic same-answer + content-token Jaccard overlap (`>= 0.50`) across MCQ↔MCQ, fill-blank↔fill-blank, and MCQ↔fill-blank.

4. **Assignment objective-task alignment (`app/ai/assignments/validation.py`, `app/ai/assignments/pipeline.py`)**
   - **Root cause:** `validate_assignment()` checked schema, chunks, and rubric totals but never verified whether tasks covered declared learning objectives.
   - **Fixes:** Added `validate_objective_coverage()` flagging uncovered domain concepts from `learning_objectives`, and strengthened `_build_draft_prompt()` so titles accurately match what tasks assess.

5. **Semantic judging batching (`app/ai/quiz/quality.py`, `app/ai/quiz/nodes.py`)**
   - Added `IndexedQuestionSemanticVerdict`, `QuizBatchSemanticVerdict`, and `LLMModuleQuizJudge.judge_batch()`. Evaluates multiple questions in one LLM call while keeping **per-question cited source chunks** strictly separate, and falls back to individual `judge()` calls for any missing/invalid index or batch error.

## Automated Verification (against `ai-postgres-test`, `pgvector/pgvector:pg16`)

- `python -m compileall -q app`: **0 errors**
- `python -m pip check`: **No broken requirements found**
- `python -m pytest tests/ -q -rs`: **315 passed, 1 skipped, 0 failed** (6.85s)
  - Includes 5 new regression tests in `tests/ai/test_quality_improvements.py` covering Tasks 1–5.
  - Only skip: `tests/tutor/test_llm_connection.py:90` (opt-in live LLM test via `RUN_REAL_LLM_TESTS=1`).
- `git diff --check`: **clean**

## Live `gemma3:4b` Smoke Test Results (timeout=240s, CPU Ollama)

| Case | Result | Time | Observed Details |
|---|---|---|---|
| `8_tutor_grounded` | **PASS** | 102.9s | Accurate lists vs tuples answer, valid citation `[1]`, `grounding_ok=true`, SSE `token`/`citations`/`done`. |
| `9_tutor_followup` | **FAIL** (honest model limitation) | 144.6s | Rewritten query valid (`"return keyword sends a value back from def in Python"`), 2 chunks retrieved. Gemma cited `[1]` (lists/tuples) twice despite wrong-citation feedback; judge rightly returned `supported=False` (`prompt_tokens=213`). When `def`/`return` is ranked `[1]`, the exact same pipeline passes (`supported=True`). |
| `10_tutor_unsupported` | **PASS** | 18.4s | Returned exact `I could not find this in the course material.` with `citations=[]`. |
| `11_assignment_generation` | **INCOMPLETE** (stopped after 300s wrapper) | >82.3s | Attempt 1 generated 2 tasks (covering both objectives) when `task_count=1`; validator rightly rejected (`Expected 1 assignment task(s), got 2.`) and triggered repair. |
| `6_three_fill_blanks` | **FAIL** (`TimeoutError`) | 240.0s | Initial gen `103.7s` + **1 batched judge call for all 3 questions** `60.5s` (caught bad #1!) + repair `67.2s` = `231.5s`; timed out during re-judging. |
| `7_mixed_quiz_split_batches` | **FAIL** (`TimeoutError`) | 240.0s | MCQ batch `75.7s` + fill-blank batch `60.6s` = `136.3s`; batched judge returned `ResponseError` (`58.5s`) and fell back to single `judge()` (`42.6s` on q0), hitting 240s wall before finishing q1/q2. |

## Embedding Compatibility Recommendation (`vector(1536)`)

- `01_schema.sql` strictly enforces `vector(1536)`. Local Ollama `nomic-embed-text` outputs **768d**.
- Fail-fast dimension checks are enforced at `SQLIngestionChunkRepository.insert_chunks()`, `SQLQuizRepository.save_quiz()`, `_handle_regenerate_question()`, and `validate_embedding_dimensions()`.
- **Do NOT** pad 768d vectors with zeros, mix models, or change the schema silently.
- **Recommended approach:**
  - Production / staging: **Azure OpenAI or OpenAI `text-embedding-3-small`** (native 1536d).
  - Local automated PostgreSQL tests: deterministic 1536d synthetic vectors (already used in `tests/test_worker_runtime_pg.py`).

## Backend Contract Impact

No breaking changes to existing FastAPI endpoints, SQL tables, migrations, or public Pydantic request/response schemas. `QuizSemanticJudgeProtocol` remains single-`judge()` compatible; `judge_batch()` is strictly opt-in via duck-typing.
