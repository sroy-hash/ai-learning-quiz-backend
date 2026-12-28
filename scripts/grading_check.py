"""Does the AI give the same marks each time? Grades the demo submission several times and compares.

    python -m scripts.grading_check [runs]

Uses the assignment in seed/demo.json and the AI provider from .env. Nothing is saved.
"""

import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

from app.ai.assignments.pipeline import AssignmentLLMAdapter, evaluate_assignment_submission
from app.ai.assignments.schemas import AssignmentTask, GeneratedAssignment, RubricCriterion
from app.ai.evaluation.metrics import evaluate_grading_consistency


async def main(runs: int) -> None:
    data = json.loads((Path(__file__).resolve().parent.parent / "seed" / "demo.json").read_text())["assignment"]
    ids = {"topic_id": uuid4(), "source_chunk_ids": [uuid4()]}
    assignment = GeneratedAssignment(
        title=data["title"],
        instructions=data["instructions"],
        difficulty="medium",
        learning_objectives=["Explain hybrid search"],
        tasks=[AssignmentTask(**{k: v for k, v in t.items() if k != "topic"}, **ids) for t in data["tasks"]],
        rubric=[
            RubricCriterion(name=c["name"], description=c["description"], max_points=c["max_marks"])
            for c in data["criteria"]
        ],
    )
    results = []
    for number in range(1, runs + 1):
        evaluation, _ = await evaluate_assignment_submission(
            course_id=uuid4(), assignment_id=uuid4(), submission_id=uuid4(), assignment=assignment,
            submission_text=data["submission"]["text"], llm=AssignmentLLMAdapter(uuid4()),
        )
        results.append(evaluation)
        print(f"run {number}: {evaluation.total_points} / {evaluation.max_points}", flush=True)
    report = evaluate_grading_consistency(results)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["consistent"] else 1)


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 3))
