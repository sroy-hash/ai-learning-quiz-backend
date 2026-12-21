import math
from uuid import uuid4

import pytest

from app.ai.quiz import (
    GeneratedFillBlankQuiz,
    GeneratedMCQQuiz,
    SourceChunk,
    check_mcq_balance,
    generate_quiz,
)
from tests.ai.quiz.fakes import FakeQuizRepository


@pytest.mark.asyncio
async def test_30_question_mixed_quiz_batched_generation():
    org_id, course_id, topic_id, trainer_id = uuid4(), uuid4(), uuid4(), uuid4()
    chunk = SourceChunk(
        chunk_id=uuid4(),
        topic_id=topic_id,
        document_name="comprehensive_course.pdf",
        page_number=1,
        content="Python fundamentals, data structures, RAG, hybrid search, and LangGraph.",
    )

    class _Retriever:
        async def get_topic_chunks(self, org_id, course_id, topic_ids):
            return [chunk]

    class _BatchedLLM:
        def __init__(self):
            self.mcq_idx = 0
            self.fb_idx = 0
            self.calls = []

        async def generate_structured(self, prompt, schema):
            self.calls.append(schema)
            # Parse requested count from prompt line
            questions = []
            if schema is GeneratedMCQQuiz:
                for line in prompt.splitlines():
                    if line.startswith("- Number of MCQs:"):
                        count = int(line.split(":")[1].strip())
                        break
                for _ in range(count):
                    i = self.mcq_idx
                    self.mcq_idx += 1
                    pos = i % 4
                    opts = [f"optA{i:02d}", f"optB{i:02d}", f"optC{i:02d}", f"optD{i:02d}"]
                    questions.append(
                        {
                            "type": "mcq",
                            "text": f"Concept question number {i + 1}?",
                            "options": opts,
                            "correct_index": pos,
                            "explanation": f"The correct option is '{opts[pos]}'.",
                            "topic_id": str(topic_id),
                            "source_chunk_ids": [str(chunk.chunk_id)],
                        }
                    )
            else:
                assert schema is GeneratedFillBlankQuiz
                for line in prompt.splitlines():
                    if line.startswith("- Number of fill-in-the-blank questions:"):
                        count = int(line.split(":")[1].strip())
                        break
                for _ in range(count):
                    i = self.fb_idx
                    self.fb_idx += 1
                    questions.append(
                        {
                            "type": "fill_blank",
                            "text": f"Concept {i + 1} relies on _____ in Python.",
                            "accepted_answers": [f"term{i + 1}"],
                            "explanation": f"term{i + 1} completes statement {i + 1}.",
                            "topic_id": str(topic_id),
                            "source_chunk_ids": [str(chunk.chunk_id)],
                        }
                    )
            return schema.model_validate({"questions": questions})

        async def embed(self, texts):
            # Exact orthogonal 32-dim basis vectors (zero duplicates across 30 questions)
            dim = 32
            out = []
            for idx, _ in enumerate(texts):
                vec = [0.0] * dim
                vec[idx % dim] = 1.0
                out.append(vec)
            return out

    repo = FakeQuizRepository()
    llm = _BatchedLLM()
    quiz_id = await generate_quiz(
        org_id=org_id,
        course_id=course_id,
        created_by=trainer_id,
        topic_ids=[topic_id],
        mcq_count=27,
        fill_blank_count=3,
        difficulty="medium",
        retriever=_Retriever(),
        llm=llm,
        repository=repo,
        generation_batch_size=5,
    )

    quiz = repo.quizzes[quiz_id]["quiz"]
    assert len(quiz.questions) == 30
    assert sum(1 for q in quiz.questions if q.type == "mcq") == 27
    assert sum(1 for q in quiz.questions if q.type == "fill_blank") == 3
    # Batched: 6 MCQ calls (5,5,5,5,5,2) + 1 fill-blank call (3) = 7 calls
    assert len(llm.calls) == 7

    balance = check_mcq_balance(quiz)
    assert balance["correct_index_distribution"] == {0: 7, 1: 7, 2: 7, 3: 6}
    assert balance["option_length_skew_indices"] == []
