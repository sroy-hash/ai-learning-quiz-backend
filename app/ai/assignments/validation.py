"""Deterministic validation rules for generated assignments and rubric evaluations."""
from __future__ import annotations

import math

from app.ai.assignments.schemas import (
    AssignmentEvaluation,
    GeneratedAssignment,
    RubricCriterion,
)
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import validate_language_script


def validate_assignment(
    assignment: GeneratedAssignment,
    *,
    chunks: list[SourceChunk],
    expected_task_count: int,
    expected_difficulty: str,
    supplied_rubric: list[RubricCriterion] | None = None,
    language: str = "en",
) -> list[str]:
    """Validate task counts, difficulty, source chunk grounding, and rubric shape."""
    errors: list[str] = []

    if assignment.difficulty != expected_difficulty:
        errors.append(
            f"Expected difficulty {expected_difficulty!r}, got {assignment.difficulty!r}."
        )

    if len(assignment.tasks) != expected_task_count:
        errors.append(
            f"Expected {expected_task_count} assignment task(s), got {len(assignment.tasks)}."
        )

    chunk_map = {c.chunk_id: c for c in chunks}
    valid_topics = {c.topic_id for c in chunks}

    seen_titles: set[str] = set()
    for idx, task in enumerate(assignment.tasks):
        norm_title = task.title.strip().casefold()
        if norm_title in seen_titles:
            errors.append(f"Task {idx} duplicates an existing task title.")
        seen_titles.add(norm_title)

        if task.topic_id not in valid_topics:
            errors.append(f"Task {idx} references an invalid topic_id.")

        for cid in task.source_chunk_ids:
            if cid not in chunk_map:
                errors.append(f"Task {idx} references unknown source chunk {cid}.")
                continue
            if chunk_map[cid].topic_id != task.topic_id:
                errors.append(
                    f"Task {idx} source chunk {cid} belongs to a different topic."
                )

    criterion_names = [c.name.strip().casefold() for c in assignment.rubric]
    if len(set(criterion_names)) != len(criterion_names):
        errors.append("Rubric criterion names must be distinct.")

    if supplied_rubric is not None:
        expected_map = {c.name.strip().casefold(): c.max_points for c in supplied_rubric}
        actual_map = {c.name.strip().casefold(): c.max_points for c in assignment.rubric}
        if expected_map != actual_map:
            errors.append("Generated assignment rubric does not match supplied rubric.")

    # When tasks specify per-task marks, validate all tasks carry marks and
    # that task totals reconcile with the rubric total (never inventing weights).
    tasks_with_marks = [t.max_marks for t in assignment.tasks if t.max_marks is not None]
    if tasks_with_marks:
        if len(tasks_with_marks) != len(assignment.tasks):
            errors.append("Either all tasks or no tasks must specify max_marks.")
        else:
            task_total = sum(tasks_with_marks)
            rubric_total = sum(c.max_points for c in assignment.rubric)
            if not math.isclose(task_total, rubric_total, rel_tol=1e-6, abs_tol=1e-6):
                errors.append(
                    f"Sum of task max_marks ({task_total}) must equal rubric total ({rubric_total})."
                )

    source_text = "\n".join(c.content for c in chunks)
    all_text = " ".join(
        [assignment.title, assignment.instructions]
        + [t.title + " " + t.prompt + " " + " ".join(t.expected_solution_points) for t in assignment.tasks]
    )
    errors.extend(
        validate_language_script(all_text, language=language, source_text=source_text)
    )

    return errors


def validate_assignment_evaluation(
    evaluation: AssignmentEvaluation,
    *,
    rubric: list[RubricCriterion],
) -> list[str]:
    """Validate structured AI evaluation strictly against the supplied rubric."""
    errors: list[str] = []

    if not rubric:
        return ["Rubric must contain at least one criterion."]

    rubric_map = {c.name.strip().casefold(): c for c in rubric}
    seen: set[str] = set()
    computed_total = 0.0
    expected_max_total = sum(c.max_points for c in rubric)

    for item in evaluation.criterion_scores:
        key = item.criterion_name.strip().casefold()
        if key not in rubric_map:
            errors.append(f"Unknown rubric criterion: {item.criterion_name!r}.")
            continue
        if key in seen:
            errors.append(f"Duplicate evaluation for criterion: {item.criterion_name!r}.")
            continue
        seen.add(key)

        expected_max = rubric_map[key].max_points
        if not math.isclose(item.max_points, expected_max, rel_tol=1e-6, abs_tol=1e-6):
            errors.append(
                f"Criterion {item.criterion_name!r} max_points mismatch: "
                f"expected {expected_max}, got {item.max_points}."
            )
        if not math.isfinite(item.awarded_points) or item.awarded_points < 0 or item.awarded_points > expected_max:
            errors.append(
                f"Criterion {item.criterion_name!r} awarded_points "
                f"{item.awarded_points} outside [0, {expected_max}]."
            )
        computed_total += item.awarded_points

    missing = set(rubric_map) - seen
    for key in sorted(missing):
        errors.append(f"Missing evaluation for rubric criterion: {rubric_map[key].name!r}.")

    if not math.isclose(evaluation.max_points, expected_max_total, rel_tol=1e-6, abs_tol=1e-6):
        errors.append(
            f"max_points mismatch: expected {expected_max_total}, got {evaluation.max_points}."
        )
    if not math.isclose(evaluation.total_points, computed_total, rel_tol=1e-6, abs_tol=1e-6):
        errors.append(
            f"total_points mismatch: expected {computed_total}, got {evaluation.total_points}."
        )

    return errors
