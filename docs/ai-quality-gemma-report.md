# AI Quality Improvements & Live Verification (`gemma3:4b`)

Branch: `full-integration` (no `org_id`, `course_id` isolation preserved, no migration changes)
Local models: Chat `gemma3:4b`, Judge `gemma3:4b`, Embeddings `nomic-embed-text` (768d)

## Implemented Fixes

1. **Tutor follow-up grounding & evidence-based citation repair (`app/ai/tutor/nodes.py`, `app/ai/tutor/prompts.py`, `app/ai/tutor/dependencies.py`)**
   - Passed resolved `(Standalone query: <rewritten>)` to `grounding_checker` and allowed faithful paraphrases supported by `<course_material>`.
   - Added actionable wrong-citation feedback in `generate_node()`.
   - Added domain-agnostic **evidence-based citation repair** in `validate_and_ground_node()`: when the judge rejects a cited answer and another retrieved chunk has strictly stronger lexical evidence, the citation is remapped and **independently re-verified through `grounding_checker`** before acceptance (`citation_repaired` flag recorded). Unsupported claims remain rejected.

2. **Fill-in-the-blank answer consistency (`app/ai/quiz/quality.py`, `app/ai/quiz/prompts.py`)**
   - Added deterministic `validate_fill_blank_substitution()` rejecting bracket symbols (`[]`, `()`, `{}`, `<>`) before bracket/brace/paren nouns and redundant adjacent words.
   - Strengthened `_FILL_BLANK_RULES` and `LLMModuleQuizJudge` prompts to substitute each accepted answer into `_____`.

3. **Conceptual duplicate detection (`app/ai/quiz/quality.py`, `app/ai/quiz/nodes.py`)**
   - Added `build_question_concept_text()`, light stemming (`_stem_token()`), and `detect_conceptual_duplicates()` combining stem similarity (`>= 0.90`), concept (`stem + answer`) similarity (`>= 0.84`), and deterministic same-answer + content-token Jaccard overlap (`>= 0.50`) across MCQ↔MCQ, fill-blank↔fill-blank, and MCQ↔fill-blank.

4. **Assignment objective-task alignment (`app/ai/assignments/validation.py`, `app/ai/assignments/pipeline.py`)**
   - Added `validate_objective_coverage()` flagging uncovered domain concepts from `learning_objectives` and strengthened `_build_draft_prompt()`.

5. **Batched semantic judging with safe fallback (`app/ai/quiz/quality.py`, `app/ai/quiz/nodes.py`)**
   - Added `LLMModuleQuizJudge.judge_batch()` with per-question index verdicts and per-question cited sources; falls back cleanly to individual `judge()` calls on batch error or missing index.

6. **Opt-in 30-question live benchmark (`tests/ai/integration/live_30_question_benchmark.py`)**
   - Diverse 6-chunk / 3-topic corpus generating **20 MCQs + 10 fill-in-the-blank questions**, checking exact counts, quality, source grounding, conceptual uniqueness, MCQ balance, and elapsed time. Not run automatically.

## Automated Verification (`ai-postgres-test`, `pgvector/pgvector:pg16`)

- `python -m compileall -q app`: **0 errors**
- `python -m pip check`: **No broken requirements found**
- `python -m pytest tests/ -q -rs`: **319 passed, 1 skipped, 0 failed** (7.09s)
  - 9 tests in `tests/ai/test_quality_improvements.py` covering Tasks 1–5 including evidence-based citation repair at positions `[1]`, `[2]`, and `[3]`, plus unsupported-claim refusal.
  - Only skip: `tests/tutor/test_llm_connection.py:90` (opt-in live LLM test via `RUN_REAL_LLM_TESTS=1`).
- `git diff --check`: **clean**

## Final Live `gemma3:4b` Smoke Results (`REQUEST_TIMEOUT_SECONDS=300`, `--timeout 900`)

| Case | Result | Time | Actual Output / Notes |
|---|---|---|---|
| `8_tutor_grounded` | **PASS** | 54.4s | Accurate lists vs tuples answer, citation `[1]`, `grounding_ok=true`, SSE `token`/`citations`/`done`. |
| `9_tutor_followup` | **PASS** | 55.5s | Valid rewrite (`"return keyword sends a value back from def in Python"`). Gemma cited `[2]` (`evidence=0.00`); evidence-based citation repair remapped to `[1]` (`evidence=1.00`) and real `gemma3:4b` judge independently verified `supported=True`. `regeneration_attempts=0`. |
| `10_tutor_unsupported` | **PASS** | 22.0s | Exact `I could not find this in the course material.`, `citations=[]`. |
| `12_assignment_evaluation` | **PASS** | 33.2s | `10.0 / 10.0`, accurate rationale referencing `def`, lists, and tuples. |
| `7_mixed_quiz_split_batches` | **PASS** | 317.2s | 3 unique, factually correct questions: MCQ (`def`, `correct_index=2`), MCQ (`try`, `correct_index=2`), fill-blank (`"Python lists are enclosed in _____ brackets."` → **`["square"]`**). Batched judge hit Ollama `ResponseError` and safely fell back to individual `judge()` calls (`39.4s`, `24.8s`, `31.5s`). |
| `6_three_fill_blanks` | **FAIL** (strict validation) | ~290s | Batched judge ran cleanly (`59.5s`, `25.3s`, then attempt 2) and repeatedly rejected q1 (`supported=False, correct=False`, empty `reason`); pipeline refused to persist invalid quiz after max repair attempts. |
| `11_assignment_generation` | **FAIL** (strict validation) | 213.9s | `validate_objective_coverage()` caught Gemma omitting `sequences` on attempts 1 & 3 and emitting 2 tasks instead of 1 on attempt 2; refused to save incomplete assignment. |

**Scorecard:** **5 / 7 PASS**, **2 / 7 strict-validation FAIL** (no invalid quiz or incomplete assignment persisted).

## Embedding Compatibility Recommendation (`vector(1536)`)

- `01_schema.sql` strictly enforces `vector(1536)`. Local Ollama `nomic-embed-text` outputs **768d**.
- Fail-fast checks remain active in `SQLIngestionChunkRepository.insert_chunks()`, `SQLQuizRepository.save_quiz()`, `_handle_regenerate_question()`, and `validate_embedding_dimensions()`.
- Do **not** pad 768d vectors or alter the schema silently. Use **Azure OpenAI / OpenAI `text-embedding-3-small`** (native 1536d) for production/staging, and deterministic 1536d synthetic vectors for local PostgreSQL tests.
