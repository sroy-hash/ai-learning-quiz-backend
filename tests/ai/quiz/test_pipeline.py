import asyncio
import pytest

from uuid import uuid4

from app.ai.quiz.pipeline import generate_quiz

from tests.ai.quiz.fakes import (
    FakeRetriever,
    FakeLLMClient,
    FakeQuizRepository
)

from tests.ai.quiz.test_schemas import sample_mcq
from tests.ai.quiz.test_quality import sample_chunk


def sample_request():

    return {
        "org_id": uuid4(),
        "course_id": uuid4(),
        "created_by": uuid4(),
        "topic_ids": [uuid4()],
        "mcq_count": 1,
        "fill_blank_count": 0,
        "difficulty": "medium",
        "retriever": FakeRetriever(),
        "llm": FakeLLMClient({}),
        "repository": FakeQuizRepository()
    }


@pytest.mark.parametrize(
    "changes, error",
    [
        (
            {"topic_ids": []},
            "At least one topic"
        ),
        (
            {"mcq_count": -1},
            "Question counts must not be negative"
        ),
        (
            {"mcq_count": 0, "fill_blank_count": 0},
            "At least one question"
        ),
        (
            {"difficulty": "invalid"},
            "Difficulty must be"
        )
    ]
)
def test_invalid_request(changes, error):

    request = sample_request()
    request.update(changes)

    with pytest.raises(ValueError, match=error):
        asyncio.run(generate_quiz(**request))


def test_complete_quiz_pipeline():

    pytest.importorskip("langgraph")

    chunk = sample_chunk()

    class FixedRetriever(FakeRetriever):

        async def get_topic_chunks(
            self, org_id, course_id, topic_ids
        ):
            return [chunk]

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [
        str(chunk.chunk_id)
    ]

    repository = FakeQuizRepository()

    request = sample_request()

    request.update({
        "topic_ids": [chunk.topic_id],
        "retriever": FixedRetriever(),
        "llm": FakeLLMClient({
            "questions": [data]
        }),
        "repository": repository
    })

    quiz_id = asyncio.run(
        generate_quiz(**request)
    )

    assert quiz_id in repository.quizzes

    record = repository.quizzes[quiz_id]

    assert record["status"] == "draft"
    assert len(record["quiz"].questions) == 1
    assert len(record["embeddings"]) == 1


def test_pipeline_exhausted_repairs():

    pytest.importorskip("langgraph")

    chunk = sample_chunk()

    class FixedRetriever(FakeRetriever):

        async def get_topic_chunks(
            self, org_id, course_id, topic_ids
        ):
            return [chunk]

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [
        str(chunk.chunk_id)
    ]

    data["options"] = [
        "List", "Tuple", "Tuple", "Dictionary"
    ]

    repository = FakeQuizRepository()

    request = sample_request()

    request.update({
        "topic_ids": [chunk.topic_id],
        "retriever": FixedRetriever(),
        "llm": FakeLLMClient({
            "questions": [data]
        }),
        "repository": repository
    })

    with pytest.raises(
        ValueError,
        match="maximum repair attempts"
    ):

        asyncio.run(generate_quiz(**request))

    assert repository.quizzes == {}


def test_pipeline_successful_repair():

    pytest.importorskip("langgraph")

    chunk = sample_chunk()

    class FixedRetriever(FakeRetriever):

        async def get_topic_chunks(
            self, org_id, course_id, topic_ids
        ):
            return [chunk]

    valid = sample_mcq()

    valid["topic_id"] = str(chunk.topic_id)
    valid["source_chunk_ids"] = [
        str(chunk.chunk_id)
    ]

    invalid = {
        **valid,
        "options": [
            "List", "Tuple", "Tuple", "Dictionary"
        ]
    }

    class RepairLLM(FakeLLMClient):

        def __init__(self):
            super().__init__({})
            self.calls = 0

        async def generate_structured(
            self, prompt, schema
        ):

            self.calls += 1

            question = (
                invalid if self.calls == 1 else valid
            )

            return schema.model_validate({
                "questions": [question]
            })

    llm = RepairLLM()
    repository = FakeQuizRepository()

    request = sample_request()

    request.update({
        "topic_ids": [chunk.topic_id],
        "retriever": FixedRetriever(),
        "llm": llm,
        "repository": repository
    })

    quiz_id = asyncio.run(
        generate_quiz(**request)
    )

    assert quiz_id in repository.quizzes
    assert llm.calls == 2

    assert (
        repository.quizzes[quiz_id]["quiz"]
        .questions[0].options
        == valid["options"]
    )