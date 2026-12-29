import asyncio
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.ai.quiz.graph import drop_node, route_after_validation
from app.ai.quiz.nodes import generate_node, repair_node, retrieve_node, save_node, validate_node
from app.ai.quiz.quality import unused_material, validate_question_quality, without_example_text
from app.ai.quiz.schemas import FillBlankQuestion, GeneratedMCQQuiz, GeneratedQuiz
from app.ai.quiz.state import QuizState
from tests.ai.quiz.fakes import FakeLLMClient, FakeQuizRepository, FakeRetriever
from tests.ai.quiz.test_quality import sample_chunk, sample_fill_blank
from tests.ai.quiz.test_schemas import sample_mcq


def sample_state() -> QuizState:

    return {
        "course_id": uuid4(),
        "created_by": uuid4(),
        "topic_ids": [uuid4()],
        "mcq_count": 2,
        "fill_blank_count": 1,
        "difficulty": "medium",
        "repair_attempts": 0
    }


def test_retrieve_node():

    state = sample_state()

    updates = asyncio.run(
        retrieve_node(
            state=state,
            retriever=FakeRetriever(),
            repository=FakeQuizRepository()
        )
    )

    assert len(updates["chunks"]) == 1

    assert (
        updates["chunks"][0].topic_id
        == state["topic_ids"][0]
    )

    assert updates["existing_embeddings"] == []


def test_retrieve_node_no_chunks():

    state = sample_state()

    state["topic_ids"] = []

    with pytest.raises(
        ValueError,
        match="No learning material was found"
    ):

        asyncio.run(
            retrieve_node(
                state=state,
                retriever=FakeRetriever(),
                repository=FakeQuizRepository()
            )
        )


def test_generate_node():

    state = sample_state()

    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["mcq_count"] = 1
    state["fill_blank_count"] = 0

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    response = {
        "questions": [data]
    }

    llm = FakeLLMClient(response)

    updates = asyncio.run(
        generate_node(
            state=state,
            llm=llm
        )
    )

    quiz = updates["generated_quiz"]

    assert isinstance(quiz, GeneratedQuiz)
    assert len(quiz.questions) == 1
    assert quiz.questions[0].topic_id == chunk.topic_id


def test_generate_node_invalid_response():

    state = sample_state()

    state["chunks"] = [sample_chunk()]

    data = sample_mcq()

    data["options"] = ["List", "Tuple"]

    response = {
        "questions": [data]
    }

    llm = FakeLLMClient(response)

    with pytest.raises(ValidationError):

        asyncio.run(
            generate_node(
                state=state,
                llm=llm
            )
        )


def test_generate_node_passes_prompt():

    state = sample_state()

    chunk = sample_chunk()

    state["chunks"] = [chunk]
    state["mcq_count"] = 1
    state["fill_blank_count"] = 0

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    class RecordingLLM(FakeLLMClient):

        async def generate_structured(self, prompt, schema):

            self.received_prompt = prompt
            self.received_schema = schema

            return await super().generate_structured(
                prompt,
                schema
            )

    llm = RecordingLLM({
        "questions": [data]
    })

    asyncio.run(
        generate_node(
            state=state,
            llm=llm
        )
    )

    assert "Number of MCQs: 1" in llm.received_prompt

    assert chunk.content in llm.received_prompt

    assert str(chunk.chunk_id) in llm.received_prompt

    assert llm.received_schema is GeneratedMCQQuiz


def test_validate_node_valid_question():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = []
    state["mcq_count"] = 1
    state["fill_blank_count"] = 0

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": [data]
    })

    llm = FakeLLMClient({})

    updates = asyncio.run(
        validate_node(state, llm)
    )

    assert updates["accepted_indices"] == [0]
    assert updates["rejected_questions"] == {}
    assert updates["count_errors"] == []
    assert len(updates["embeddings"]) == 1


def test_validate_node_invalid_quality():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = []
    state["mcq_count"] = 1
    state["fill_blank_count"] = 0

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    data["options"] = [
        "List", "Tuple", "Tuple", "Dictionary"
    ]

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": [data]
    })

    updates = asyncio.run(
        validate_node(state, FakeLLMClient({}))
    )

    assert updates["accepted_indices"] == []

    assert (
        "MCQ options must be distinct."
        in updates["rejected_questions"][0]
    )


def test_validate_node_existing_duplicate():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = [[1.0, 0.0, 0.0]]
    state["mcq_count"] = 1
    state["fill_blank_count"] = 0

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": [data]
    })

    updates = asyncio.run(
        validate_node(state, FakeLLMClient({}))
    )

    assert updates["accepted_indices"] == []

    assert (
        "existing course question"
        in updates["rejected_questions"][0][0]
    )


def test_validate_node_index_mapping():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = []
    state["mcq_count"] = 3
    state["fill_blank_count"] = 0

    questions = []

    for index in range(3):

        data = sample_mcq()

        data["topic_id"] = str(chunk.topic_id)
        data["source_chunk_ids"] = [str(chunk.chunk_id)]

        if index == 0:
            data["options"] = [
                "List", "Tuple", "Tuple", "Dictionary"
            ]

        questions.append(data)

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": questions
    })

    updates = asyncio.run(
        validate_node(state, FakeLLMClient({}))
    )

    assert updates["accepted_indices"] == [1]

    assert set(updates["rejected_questions"]) == {0, 2}

    assert (
        "another generated question"
        in updates["rejected_questions"][2][0]
    )


def test_validate_node_count_mismatch():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = []
    state["mcq_count"] = 3
    state["fill_blank_count"] = 0

    data = sample_mcq()

    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": [data]
    })

    updates = asyncio.run(
        validate_node(state, FakeLLMClient({}))
    )

    assert updates["accepted_indices"] == [0]

    assert (
        "Expected 3 MCQs, received 1."
        in updates["count_errors"]
    )


def test_validate_node_embedding_count_mismatch():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = []
    state["mcq_count"] = 1
    state["fill_blank_count"] = 0

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": [sample_mcq()]
    })

    class BrokenLLM(FakeLLMClient):

        async def embed(self, texts):
            return []

    with pytest.raises(
        ValueError,
        match="Embedding count does not match"
    ):

        asyncio.run(
            validate_node(state, BrokenLLM({}))
        )


def sample_repair_state():

    state = sample_state()
    chunk = sample_chunk()

    state["topic_ids"] = [chunk.topic_id]
    state["chunks"] = [chunk]
    state["existing_embeddings"] = []

    state["mcq_count"] = 2
    state["fill_blank_count"] = 0

    valid_question = sample_mcq()

    valid_question["topic_id"] = str(chunk.topic_id)
    valid_question["source_chunk_ids"] = [
        str(chunk.chunk_id)
    ]

    invalid_question = sample_mcq()

    invalid_question["topic_id"] = str(chunk.topic_id)
    invalid_question["source_chunk_ids"] = [
        str(chunk.chunk_id)
    ]

    invalid_question["options"] = [
        "List", "Tuple", "Tuple", "Dictionary"
    ]

    state["generated_quiz"] = GeneratedQuiz.model_validate({
        "questions": [
            valid_question,
            invalid_question
        ]
    })

    state["accepted_indices"] = [0]

    state["rejected_questions"] = {
        1: ["MCQ options must be distinct."]
    }

    state["count_errors"] = []

    return state


def test_repair_node_success():

    state = sample_repair_state()

    chunk = state["chunks"][0]

    replacement = sample_mcq()

    replacement["text"] = (
        "Can a tuple be modified after creation?"
    )

    replacement["topic_id"] = str(chunk.topic_id)
    replacement["source_chunk_ids"] = [
        str(chunk.chunk_id)
    ]

    llm = FakeLLMClient({
        "questions": [replacement]
    })

    updates = asyncio.run(
        repair_node(state, llm)
    )

    repaired_quiz = updates["generated_quiz"]

    assert len(repaired_quiz.questions) == 2

    assert repaired_quiz.questions[1].text == replacement["text"]

    assert updates["repair_attempts"] == 1


def test_repair_of_a_duplicate_never_shows_the_refused_question_as_a_template():
    class Recorder(FakeLLMClient):
        calls: list = []

        async def generate_structured(self, prompt, schema, *, temperature=0.0):
            self.calls.append((prompt, temperature))
            return await super().generate_structured(prompt=prompt, schema=schema)

    state = sample_repair_state()
    state["rejected_questions"] = {1: ["Conceptually similar to another question (index 0)."]}
    first = state["generated_quiz"].questions[1]
    first.text = "Which first question was refused?"
    second = {**sample_mcq(), "text": "Which second question was refused as well?"}
    second["topic_id"] = str(state["chunks"][0].topic_id)
    second["source_chunk_ids"] = [str(state["chunks"][0].chunk_id)]
    llm = Recorder({"questions": [second]})

    state.update(asyncio.run(repair_node(state, llm)))
    asyncio.run(repair_node(state, llm))

    (prompt_1, heat_1), (prompt_2, heat_2) = llm.calls
    assert "REJECTED QUESTION" not in prompt_1 and "different fact" in prompt_1
    assert first.text in prompt_2 and second["text"] in prompt_2  # it remembers every refused one
    assert heat_2 > heat_1


def test_repair_node_preserves_accepted():

    state = sample_repair_state()

    original_question = state["generated_quiz"].questions[0]

    llm = FakeLLMClient({
        "questions": [sample_mcq()]
    })

    updates = asyncio.run(
        repair_node(state, llm)
    )

    assert (
        updates["generated_quiz"].questions[0]
        == original_question
    )


def test_repair_node_multiple_replacements():

    state = sample_repair_state()

    original_question = state["generated_quiz"].questions[1]

    llm = FakeLLMClient({
        "questions": [
            sample_mcq(),
            sample_mcq()
        ]
    })

    updates = asyncio.run(
        repair_node(state, llm)
    )

    assert (
        updates["generated_quiz"].questions[1]
        == original_question
    )

    assert updates["repair_attempts"] == 1


def test_repair_node_wrong_question_type():

    state = sample_repair_state()

    original_question = state["generated_quiz"].questions[1]

    llm = FakeLLMClient({
        "questions": [sample_fill_blank()]
    })

    updates = asyncio.run(
        repair_node(state, llm)
    )

    assert (
        updates["generated_quiz"].questions[1]
        == original_question
    )


def test_repair_node_max_attempts():

    state = sample_repair_state()

    state["repair_attempts"] = 2

    with pytest.raises(
        ValueError,
        match="Maximum repair attempts reached"
    ):

        asyncio.run(
            repair_node(
                state,
                FakeLLMClient({})
            )
        )


def test_repair_node_invalid_response():

    state = sample_repair_state()

    original_question = state["generated_quiz"].questions[1]

    invalid_replacement = sample_mcq()

    invalid_replacement["options"] = [
        "List", "Tuple"
    ]

    llm = FakeLLMClient({
        "questions": [invalid_replacement]
    })

    updates = asyncio.run(
        repair_node(state, llm)
    )

    assert (
        updates["generated_quiz"].questions[1]
        == original_question
    )

    assert updates["repair_attempts"] == 1


def test_repair_node_does_not_mutate_state():

    state = sample_repair_state()

    original_data = state["generated_quiz"].model_dump()

    llm = FakeLLMClient({
        "questions": [sample_mcq()]
    })

    asyncio.run(
        repair_node(state, llm)
    )

    assert (
        state["generated_quiz"].model_dump()
        == original_data
    )

    assert state["repair_attempts"] == 0


def test_repair_missing_questions():

    state = sample_repair_state()
    chunk = state["chunks"][0]

    state["mcq_count"] = 3
    state["accepted_indices"] = [0]
    state["rejected_questions"] = {}

    state["generated_quiz"] = GeneratedQuiz(
        questions=[state["generated_quiz"].questions[0]]
    )

    data = sample_mcq()
    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    llm = FakeLLMClient({
        "questions": [data, data]
    })

    updates = asyncio.run(repair_node(state, llm))

    assert len(updates["generated_quiz"].questions) == 3


def test_repair_excessive_questions():

    state = sample_repair_state()

    state["mcq_count"] = 1
    state["rejected_questions"] = {}
    state["accepted_indices"] = [0, 1]

    updates = asyncio.run(
        repair_node(state, FakeLLMClient({}))
    )

    assert len(updates["generated_quiz"].questions) == 1


def test_repair_missing_fill_blank():

    state = sample_repair_state()
    chunk = state["chunks"][0]

    state["fill_blank_count"] = 1
    state["accepted_indices"] = [0, 1]
    state["rejected_questions"] = {}

    data = sample_fill_blank()
    data["topic_id"] = str(chunk.topic_id)
    data["source_chunk_ids"] = [str(chunk.chunk_id)]

    llm = FakeLLMClient({
        "questions": [data]
    })

    updates = asyncio.run(repair_node(state, llm))

    quiz = updates["generated_quiz"]

    assert len(quiz.questions) == 3
    assert quiz.questions[-1].type == "fill_blank"


def test_save_node_success():

    state = sample_repair_state()

    state["generated_quiz"] = GeneratedQuiz(
        questions=[state["generated_quiz"].questions[0]]
    )

    state["mcq_count"] = 1

    state.update(
        asyncio.run(
            validate_node(state, FakeLLMClient({}))
        )
    )

    repository = FakeQuizRepository()

    updates = asyncio.run(
        save_node(state, repository)
    )

    quiz_id = updates["quiz_id"]

    assert quiz_id in repository.quizzes
    assert repository.quizzes[quiz_id]["status"] == "draft"
    assert repository.quizzes[quiz_id]["course_id"] == state["course_id"]
    assert repository.quizzes[quiz_id]["course_id"] == state["course_id"]


def test_save_node_rejected_questions():

    state = sample_repair_state()

    state["embeddings"] = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0]
    ]

    repository = FakeQuizRepository()

    with pytest.raises(
        ValueError,
        match="Cannot save quiz containing rejected questions"
    ):
        asyncio.run(save_node(state, repository))

    assert repository.quizzes == {}


def test_save_node_count_errors():

    state = sample_repair_state()

    state["rejected_questions"] = {}

    state["count_errors"] = [
        "Expected 3 MCQs, received 2."
    ]

    state["embeddings"] = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0]
    ]

    repository = FakeQuizRepository()

    with pytest.raises(
        ValueError,
        match="Cannot save quiz with incorrect question counts"
    ):
        asyncio.run(save_node(state, repository))

    assert repository.quizzes == {}


def test_used_sentences_are_hidden_but_never_the_whole_material():
    material = "# Plants\nWater a plant when the top soil feels dry.\nStanding water rots the roots."
    left = unused_material(material, ["When to water a plant? [answer: When the top soil feels dry]"])
    assert "Standing water" in left and "feels dry" not in left
    everything = ["water plant top soil feels dry", "standing water rots roots"]
    assert unused_material(material, everything) == material


def test_the_example_of_the_instructions_does_not_reach_the_learner():
    question = FillBlankQuestion(
        type="fill_blank", text="Roots need _____.", accepted_answers=["oxygen"], topic_id=uuid4(),
        explanation="Python lists are enclosed in square brackets.", source_chunk_ids=[uuid4()],
    )
    assert without_example_text(question).explanation == "Roots need oxygen."


def test_questions_that_still_fail_are_dropped_and_the_rest_is_kept():
    state = sample_repair_state()
    state.update(repair_attempts=2, embeddings=[[1.0], [2.0]], count_errors=["Expected 1 more."])
    assert route_after_validation(state) == "top_up"  # first new questions from other passages
    state.update(topped_up=True)
    assert route_after_validation(state) == "drop"
    good = state["generated_quiz"].questions[0]
    state.update(asyncio.run(drop_node(state)))
    assert state["generated_quiz"].questions == [good] and state["embeddings"] == [[1.0]]
    assert route_after_validation(state) == "save"
    state.update(accepted_indices=[], rejected_questions={0: ["bad"]})
    assert route_after_validation(state) == "fail"  # nothing good is left


def test_a_blank_whose_answer_is_printed_in_the_sentence_is_refused():
    def question(text: str) -> FillBlankQuestion:
        return FillBlankQuestion(
            type="fill_blank", text=text, accepted_answers=["drainage"], topic_id=uuid4(),
            explanation="Water can escape.", source_chunk_ids=[uuid4()],
        )

    assert validate_question_quality(question("_____ drainage holes let surplus water escape."))
    assert not validate_question_quality(question("A _____ hole lets surplus water escape."))


def test_a_reworded_question_hides_the_sentence_it_came_from():
    material = (
        "An embedding is a list of numbers that represents the meaning of a text, made by a separate small model.\n"
        "Documents are split at headings and paragraphs."
    )
    left = unused_material(material, ["What does an embedding represent? [answer: The meaning of a text]"])
    assert "embedding" not in left and "headings" in left


def test_a_second_quiz_does_not_see_the_facts_of_the_first():
    class Repository(FakeQuizRepository):
        async def get_existing_question_facts(self, course_id):
            return ["What do roots need? [answer: Roots need oxygen]"]

    class Retriever:
        async def get_topic_chunks(self, course_id, topic_ids):
            return [chunk]

    class Recorder(FakeLLMClient):
        prompt = ""

        async def generate_structured(self, prompt, schema, *, temperature=0.0):
            self.prompt = prompt
            return await super().generate_structured(prompt=prompt, schema=schema)

    state = {**sample_state(), "mcq_count": 2, "fill_blank_count": 0}
    chunk = sample_chunk().model_copy(update={"content": "Roots need oxygen.\nWinter plants grow slowly outside."})
    state["topic_ids"] = [chunk.topic_id]
    state.update(asyncio.run(retrieve_node(state, Retriever(), Repository())))
    question = {**sample_mcq(), "topic_id": str(chunk.topic_id), "source_chunk_ids": [str(chunk.chunk_id)]}
    llm = Recorder({"questions": [question]})
    asyncio.run(generate_node(state, llm, generation_batch_size=1))
    assert "Winter plants" in llm.prompt and "Roots need" not in llm.prompt
