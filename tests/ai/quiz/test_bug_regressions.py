"""Regression tests for all 5 live AI integration bugs."""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.assignments import (
    AssignmentDraft,
    RubricCriterion,
    generate_assignment,
)
from app.ai.llm.adapters.ollama import OllamaAdapter
from app.ai.llm.schemas import ChatMessage as LLMChatMessage, StructuredOutputError
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.pipeline import generate_quiz
from app.ai.quiz.prompts import build_quiz_prompt, build_repair_prompt
from app.ai.quiz.quality import (
    QuestionSemanticVerdict,
    validate_mcq_explanation_consistency,
    validate_question_quality,
)
from app.ai.quiz.schemas import (
    FillBlankQuestion,
    GeneratedFillBlankQuiz,
    GeneratedMCQQuiz,
    MCQQuestion,
)
from app.ai.tutor import (
    NOT_FOUND_MESSAGE,
    ContextChunk,
    GroundingVerdict,
    run_tutor,
)
from tests.ai.quiz.fakes import FakeQuizRepository


def _chunk(content="The import keyword loads an external module into the current file."):
    return SourceChunk(
        chunk_id=uuid4(),
        topic_id=uuid4(),
        document_name="python_basics.txt",
        page_number=1,
        content=content,
    )


class _StaticTopicRetriever:
    def __init__(self, chunks):
        self._chunks = chunks

    async def get_topic_chunks(self, org_id, course_id, topic_ids):
        return self._chunks


# --- BUG 1: Incorrect MCQ answer index ----------------------------------------

def test_bug1_detects_exact_import_vs_class_index_mismatch():
    chunk = _chunk()
    bad_mcq = MCQQuestion(
        type="mcq",
        text="What is the keyword used to load an external module into the current file in Python?",
        options=["def", "return", "class", "import"],
        correct_index=2,  # points to "class", NOT "import" (index 3)
        explanation="The keyword used to load an external module into the current file in Python is 'import'.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )
    errors = validate_question_quality(bad_mcq)
    assert any("conflicts with explanation" in e for e in errors)
    assert validate_mcq_explanation_consistency(bad_mcq)

    fixed_mcq = bad_mcq.model_copy(update={"correct_index": 3})
    assert validate_question_quality(fixed_mcq) == []

    # Also catch the unquoted multi-word shift observed live (return -> "loads a module")
    shifted_return = MCQQuestion(
        type="mcq",
        text="Python Basics: What does the return keyword do?",
        options=[
            "defines a function",
            "sends a value back",
            "loads a module",
            "iterates over a sequence",
        ],
        correct_index=2,  # "loads a module", should be 1 ("sends a value back")
        explanation="The return keyword sends a value back from a function to the caller.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )
    assert any("sends a value back" in e for e in validate_question_quality(shifted_return))
    assert validate_question_quality(shifted_return.model_copy(update={"correct_index": 1})) == []


@pytest.mark.asyncio
async def test_bug1_semantic_judge_rejects_and_repairs_wrong_mcq_before_save():
    chunk = _chunk()
    wrong_mcq = {
        "type": "mcq",
        "text": "Which keyword loads an external module?",
        "options": ["def", "return", "class", "import"],
        "correct_index": 2,
        "explanation": "The class keyword loads modules.",  # consistent wrong claim -> only judge catches!
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }
    right_mcq = {
        **wrong_mcq,
        "correct_index": 3,
        "explanation": "The import keyword loads an external module.",
    }

    class _SeqLLM:
        def __init__(self):
            self.calls = 0

        async def generate_structured(self, prompt, schema):
            self.calls += 1
            data = wrong_mcq if self.calls == 1 else right_mcq
            return schema.model_validate({"questions": [data]})

        async def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    class _Judge:
        async def judge(self, question, chunks):
            if question.correct_index != 3:
                return QuestionSemanticVerdict(
                    supported_by_source=True,
                    answer_is_correct=False,
                    reason="'class' defines a class; 'import' loads modules.",
                )
            return QuestionSemanticVerdict(
                supported_by_source=True,
                answer_is_correct=True,
                reason="Correct.",
            )

    repo = FakeQuizRepository()
    qid = await generate_quiz(
        org_id=uuid4(),
        course_id=uuid4(),
        created_by=uuid4(),
        topic_ids=[chunk.topic_id],
        mcq_count=1,
        fill_blank_count=0,
        difficulty="easy",
        retriever=_StaticTopicRetriever([chunk]),
        llm=_SeqLLM(),
        repository=repo,
        semantic_judge=_Judge(),
    )
    saved = repo.quizzes[qid]["quiz"].questions[0]
    assert saved.correct_index == 3
    assert saved.options[saved.correct_index] == "import"


# --- BUG 2 & BUG 3: Type-specific prompts & no auto-inserted blank ------------

def test_bug2_bug3_type_specific_prompts_isolate_rules():
    chunk = _chunk()
    fb_prompt = build_quiz_prompt([chunk], mcq_count=0, fill_blank_count=3, difficulty="easy")
    assert "MCQ RULES" not in fb_prompt
    assert "_____" in fb_prompt
    assert "Number of fill-in-the-blank questions: 3" in fb_prompt

    mcq_prompt = build_quiz_prompt([chunk], mcq_count=3, fill_blank_count=0, difficulty="easy")
    assert "FILL-IN-THE-BLANK RULES" not in mcq_prompt
    assert "options[correct_index]" in mcq_prompt

    bad_fb = FillBlankQuestion(
        type="fill_blank",
        text="Which keyword loads an external module?",
        accepted_answers=["import"],
        explanation="import loads modules.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )
    repair_prompt = build_repair_prompt(
        question=bad_fb,
        errors=["Fill-in-the-blank question must contain exactly one blank (found 0)."],
        chunks=[chunk],
        accepted_questions=[],
        difficulty="easy",
    )
    assert "CRITICAL FIX" in repair_prompt
    assert "MCQ RULES" not in repair_prompt
    assert "_____" in repair_prompt


@pytest.mark.asyncio
async def test_bug3_mixed_quiz_never_auto_inserts_blank_and_repairs_strictly():
    chunk = _chunk()
    mcq = {
        "type": "mcq",
        "text": "Which keyword loads an external module?",
        "options": ["def", "return", "class", "import"],
        "correct_index": 3,
        "explanation": "The import keyword loads an external module.",
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }
    bad_fb = {
        "type": "fill_blank",
        "text": "Which keyword loads a module?",  # missing _____
        "accepted_answers": ["import"],
        "explanation": "import loads modules.",
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }

    class _AlwaysMissingBlankLLM:
        async def generate_structured(self, prompt, schema):
            if schema is GeneratedMCQQuiz:
                return schema.model_validate({"questions": [mcq]})
            assert schema is GeneratedFillBlankQuiz
            return schema.model_validate({"questions": [bad_fb]})

        async def embed(self, texts):
            return [[1.0 if i == j else 0.0 for j in range(3)] for i in range(len(texts))]

    repo = FakeQuizRepository()
    with pytest.raises(ValueError, match="exactly one blank"):
        await generate_quiz(
            org_id=uuid4(),
            course_id=uuid4(),
            created_by=uuid4(),
            topic_ids=[chunk.topic_id],
            mcq_count=1,
            fill_blank_count=1,
            difficulty="easy",
            retriever=_StaticTopicRetriever([chunk]),
            llm=_AlwaysMissingBlankLLM(),
            repository=repo,
            split_mixed_batches=True,
        )
    assert repo.quizzes == {}


# --- BUG 4: Tutor missing citation recovery & unanswerable refusal ------------

@pytest.mark.asyncio
async def test_bug4_tutor_recovers_missing_citation_without_false_refusal():
    org_id, course_id = str(uuid4()), str(uuid4())
    chunks = [
        ContextChunk(
            chunk_id="c-lists",
            document_name="python_basics.txt",
            page_number=1,
            content="Python lists are mutable. Python tuples are immutable.",
        )
    ]
    calls = []

    async def retriever(q, o, c):
        return chunks

    async def llm(messages):
        calls.append(messages)
        if len(calls) == 1:
            return "Lists are mutable and tuples are immutable."  # missing [1]
        assert "[1]" in messages[-1]["content"]
        return "Lists are mutable and tuples are immutable [1]."

    async def grounding(q, a, cs):
        return GroundingVerdict(supported=True, reason="Directly stated.")

    res = await run_tutor(
        org_id=org_id,
        course_id=course_id,
        question="What is the difference between Python lists and tuples?",
        retriever=retriever,
        llm=llm,
        grounding_checker=grounding,
    )
    assert res.refused is False
    assert res.grounding_ok is True
    assert res.regeneration_attempts == 1
    assert res.citations[0].chunk_id == "c-lists"

    # Unanswerable question must still refuse with exact NOT_FOUND_MESSAGE.
    async def empty_retriever(q, o, c):
        return []

    refused = await run_tutor(
        org_id=org_id,
        course_id=course_id,
        question="Who won the 2022 FIFA World Cup?",
        retriever=empty_retriever,
        llm=llm,
    )
    assert refused.answer == NOT_FOUND_MESSAGE
    assert refused.citations == []
    assert refused.refused is True


# --- BUG 5: Ollama truncation detection & assignment bounded recovery ---------

@pytest.mark.asyncio
async def test_bug5_ollama_adapter_rejects_truncated_structured_output():
    adapter = OllamaAdapter()

    async def fake_chat(**kwargs):
        return {
            "message": {"content": '{"title": "cut off'},
            "done_reason": "length",
            "prompt_eval_count": 100,
            "eval_count": 1024,
        }

    adapter._client = SimpleNamespace(chat=fake_chat)
    with pytest.raises(ValueError, match="truncated at token limit"):
        await adapter.chat(
            [LLMChatMessage(role="user", content="Generate")],
            model="qwen2.5:1.5b",
            response_model=AssignmentDraft,
        )


@pytest.mark.asyncio
async def test_bug5_assignment_recovers_from_truncated_json_with_compact_draft():
    chunk = _chunk("Python lists are mutable; tuples are immutable.")
    rubric = [RubricCriterion(name="Accuracy", description="Correct facts.", max_points=10)]
    seen_schemas = []

    class _RecoveringLLM:
        def __init__(self):
            self.calls = 0

        async def generate_structured(self, prompt, schema, *, caller):
            seen_schemas.append(schema)
            self.calls += 1
            if self.calls == 1:
                raise StructuredOutputError(
                    "Ollama structured output truncated at token limit (done_reason='length').",
                    code="structured_output_truncated",
                )
            return schema.model_validate(
                {
                    "title": "Lists vs Tuples",
                    "instructions": "Explain mutability briefly.",
                    "tasks": [
                        {
                            "title": "Mutability",
                            "prompt": "Compare lists and tuples.",
                            "expected_solution_points": ["Lists mutable", "Tuples immutable"],
                            "topic_id": str(chunk.topic_id),
                            "source_chunk_ids": [str(chunk.chunk_id)],
                        }
                    ],
                }
            )

    assignment, _ = await generate_assignment(
        org_id=uuid4(),
        course_id=uuid4(),
        created_by=uuid4(),
        topic_ids=[chunk.topic_id],
        task_count=1,
        difficulty="easy",
        learning_objectives=["Compare lists and tuples."],
        retriever=_StaticTopicRetriever([chunk]),
        llm=_RecoveringLLM(),
        rubric=rubric,
    )
    assert seen_schemas == [AssignmentDraft, AssignmentDraft]
    assert assignment.rubric == rubric
    assert assignment.difficulty == "easy"


# --- Default semantic validation, save_node guard & language enforcement ------

@pytest.mark.asyncio
async def test_default_generate_quiz_enables_semantic_judge_for_quiz_llm_adapter(monkeypatch):
    from app.ai.quiz.llm_adapter import QuizLLMAdapter
    from app.ai.quiz.quality import LLMModuleQuizJudge

    chunk = _chunk()
    judge_calls = []

    async def fake_judge(self, question, chunks):
        judge_calls.append(question.text)
        return QuestionSemanticVerdict(
            supported_by_source=True,
            answer_is_correct=True,
            reason="Verified.",
        )

    monkeypatch.setattr(LLMModuleQuizJudge, "judge", fake_judge)

    async def fake_generate(self, prompt, schema):
        return schema.model_validate(
            {
                "questions": [
                    {
                        "type": "mcq",
                        "text": "Which keyword loads a module?",
                        "options": ["def", "return", "class", "import"],
                        "correct_index": 3,
                        "explanation": "The import keyword loads an external module.",
                        "topic_id": str(chunk.topic_id),
                        "source_chunk_ids": [str(chunk.chunk_id)],
                    }
                ]
            }
        )

    async def fake_embed(self, texts):
        return [[1.0, 0.0, 0.0] for _ in texts]

    monkeypatch.setattr(QuizLLMAdapter, "generate_structured", fake_generate)
    monkeypatch.setattr(QuizLLMAdapter, "embed", fake_embed)

    org_id = uuid4()
    repo = FakeQuizRepository()
    # Notice: NO semantic_judge flag passed — normal entry point!
    await generate_quiz(
        org_id=org_id,
        course_id=uuid4(),
        created_by=uuid4(),
        topic_ids=[chunk.topic_id],
        mcq_count=1,
        fill_blank_count=0,
        difficulty="easy",
        retriever=_StaticTopicRetriever([chunk]),
        llm=QuizLLMAdapter(org_id),
        repository=repo,
    )
    assert len(judge_calls) == 1


@pytest.mark.asyncio
async def test_save_node_refuses_inconsistent_mcq_even_if_validate_bypassed():
    from app.ai.quiz.nodes import save_node
    from app.ai.quiz.schemas import GeneratedQuiz

    chunk = _chunk()
    bad_mcq = MCQQuestion(
        type="mcq",
        text="Which keyword loads an external module?",
        options=["def", "return", "class", "import"],
        correct_index=2,  # "class", conflicts with explanation naming 'import'
        explanation="The keyword is 'import'.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )
    repo = FakeQuizRepository()
    state = {
        "org_id": uuid4(),
        "course_id": uuid4(),
        "created_by": uuid4(),
        "topic_ids": [chunk.topic_id],
        "mcq_count": 1,
        "fill_blank_count": 0,
        "difficulty": "easy",
        "generated_quiz": GeneratedQuiz(questions=[bad_mcq]),
        "embeddings": [[1.0, 0.0, 0.0]],
        "accepted_indices": [0],
        "rejected_questions": {},
        "count_errors": [],
        "repair_attempts": 0,
    }
    with pytest.raises(ValueError, match="failed final validation"):
        await save_node(state, repo)
    assert repo.quizzes == {}


@pytest.mark.asyncio
async def test_english_language_enforcement_rejects_chinese_drift_and_repairs():
    from app.ai.quiz.quality import validate_language_script

    assert validate_language_script("Python的基本语法中，哪个关键字定义函数？", language="en")
    # Allowed if the exact non-Latin script genuinely appears in the source material.
    assert validate_language_script("Translate 你好", language="en", source_text="你好 means hello") == []

    chunk = _chunk("The def keyword defines a function in Python.")
    chinese_q = {
        "type": "mcq",
        "text": "Python的基本语法中，以下哪个关键字用于定义一个函数？",
        "options": ["def", "return", "class", "import"],
        "correct_index": 0,
        "explanation": "在Python中，定义一个函数使用的关键字是'def'。",
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }
    english_q = {
        "type": "mcq",
        "text": "Which keyword defines a function in Python?",
        "options": ["def", "return", "class", "import"],
        "correct_index": 0,
        "explanation": "In Python, the 'def' keyword defines a function.",
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }

    class _LangRepairLLM:
        def __init__(self):
            self.calls = 0

        async def generate_structured(self, prompt, schema):
            self.calls += 1
            return schema.model_validate({"questions": [chinese_q if self.calls == 1 else english_q]})

        async def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    repo = FakeQuizRepository()
    qid = await generate_quiz(
        org_id=uuid4(),
        course_id=uuid4(),
        created_by=uuid4(),
        topic_ids=[chunk.topic_id],
        mcq_count=1,
        fill_blank_count=0,
        difficulty="easy",
        language="en",
        retriever=_StaticTopicRetriever([chunk]),
        llm=_LangRepairLLM(),
        repository=repo,
    )
    saved = repo.quizzes[qid]["quiz"].questions[0]
    assert "Which keyword defines" in saved.text
