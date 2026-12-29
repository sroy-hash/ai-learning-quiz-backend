"""The AI reads a submission twice; a third reading settles a difference."""

import re
from uuid import uuid4

import pytest

from app.ai.assignments import RubricCriterion, evaluate_assignment_submission
from app.ai.assignments.schemas import AssignmentTask, GeneratedAssignment

ASSIGNMENT = GeneratedAssignment(
    title="Loops", instructions="Write.", difficulty="easy", learning_objectives=["loops"],
    tasks=[AssignmentTask(title="T", prompt="P", expected_solution_points=["x"], topic_id=uuid4(), source_chunk_ids=[uuid4()])],
    rubric=[RubricCriterion(name=n, description=n, max_points=m) for n, m in (("Correct", 10), ("Clear", 5))],
)


class Reader:
    """Gives the marks of each reading in turn, with a sum that is wrong on purpose."""

    def __init__(self, *readings) -> None:
        self.readings = list(readings)
        self.orders: list[list[str]] = []

    async def generate_structured(self, prompt, schema, *, caller):
        self.orders.append(re.findall(r'"name": "(\w+)"', prompt))
        marks = self.readings.pop(0)
        if marks is None:
            raise ValueError("unusable")
        return schema(
            criterion_scores=[
                {"criterion_name": n, "awarded_points": p, "max_points": m, "rationale": f"{n} {p}"}
                for n, p, m in (("Correct", marks[0], 10), ("Clear", marks[1], 5))
            ],
            total_points=99, max_points=1, overall_feedback=f"{marks}",
        )


async def grade(reader: Reader):
    result, _ = await evaluate_assignment_submission(
        course_id=uuid4(), assignment_id=uuid4(), submission_id=uuid4(), assignment=ASSIGNMENT,
        submission_text="for i in range(3): print(i)", llm=reader,
    )
    return result, [c.awarded_points for c in result.criterion_scores]


@pytest.mark.asyncio
async def test_two_readings_that_agree_are_averaged_to_half_marks() -> None:
    reader = Reader((8, 4), (7.3, 4.5))
    result, marks = await grade(reader)
    assert marks == [7.5, 4.5]
    assert (result.total_points, result.max_points) == (12, 15)
    assert reader.orders == [["Correct", "Clear"], ["Clear", "Correct"]]


@pytest.mark.asyncio
async def test_a_third_reading_settles_a_difference() -> None:
    reader = Reader((9, 4), (4, 4), (8, 4))
    result, marks = await grade(reader)
    assert marks == [8, 4] and not reader.readings
    assert result.criterion_scores[0].rationale == "Correct 8"


@pytest.mark.asyncio
async def test_one_usable_reading_is_enough_and_none_is_an_error() -> None:
    assert (await grade(Reader(None, (6, 3))))[1] == [6, 3]
    with pytest.raises(ValueError, match="unusable"):
        await grade(Reader(None, None))
