"""Deterministic validation rules for generated assignments and rubric evaluations."""
from __future__ import annotations

import math
import re

from app.ai.assignments.schemas import (
    AssignmentEvaluation,
    AssignmentTask,
    GeneratedAssignment,
    RubricCriterion,
)
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import validate_language_script

_OBJ_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_OBJ_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "into", "using", "used",
    "how", "what", "when", "where", "which", "both", "each", "their", "about",
    "explain", "describe", "understand", "demonstrate", "identify", "compare",
    "contrast", "apply", "analyze", "define", "list", "show", "write", "create",
    "differentiate", "between", "python", "basics", "concepts", "key", "main",
    # Everyday words that name no concept, so their absence says nothing about coverage.
    "together", "work", "works", "working", "make", "makes", "does", "have", "they", "them", "these", "those",
    "such", "than", "then", "more", "most", "some", "many", "very", "well", "will", "able", "also", "various",
    "understanding", "knowledge", "skill", "skills", "practical", "basic", "ability",
    "different", "important", "importance", "learn", "learner", "learners", "student", "students", "know",
    "discuss", "summarize", "summarise", "outline", "recognize", "recognise", "evaluate", "illustrate",
})
_OBJ_SUFFIXES = (
    "ications", "ication", "ations", "ation", "ators", "ator", "ating", "ates", "ated", "ate",
    "ions", "ion", "ings", "ing", "ers", "er", "als", "al", "ed", "es", "e", "s", "y",
)


def _root(word: str) -> str:
    """Rough word root, so that "retrieval", "retrieve" and "retriever" count as the same concept."""
    for suffix in _OBJ_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 5:
            return word[: -len(suffix)]
    return word


def _domain_terms(text: str) -> set[str]:
    return {
        tok
        for tok in _OBJ_TOKEN_RE.findall(text.casefold())
        if len(tok) >= 4 and tok not in _OBJ_STOPWORDS
    }


def objective_terms(objectives: list[str]) -> list[str]:
    """The concept words the tasks must mention, in reading order."""
    words = [tok for objective in objectives for tok in _OBJ_TOKEN_RE.findall(objective.casefold())]
    return [tok for tok in dict.fromkeys(words) if len(tok) >= 4 and tok not in _OBJ_STOPWORDS]


def _term_stem_match(term: str, corpus_tokens: set[str]) -> bool:
    if term in corpus_tokens:
        return True
    if _root(term) in {_root(tok) for tok in corpus_tokens}:
        return True
    stem = term.rstrip("s") if len(term) > 4 else term
    return any(tok == stem or tok.startswith(stem) or stem.startswith(tok.rstrip("s")) for tok in corpus_tokens if len(tok) >= 4)


def objectives_without_shared_words(objectives: list[str], chunks: list[SourceChunk]) -> list[str]:
    """Objectives of which the material uses no concept word. They may be off-topic, or say the same differently."""
    material = _domain_terms(" ".join(c.content for c in chunks))
    return [
        objective
        for objective in objectives
        if (terms := _domain_terms(objective)) and not any(_term_stem_match(t, material) for t in terms)
    ]


def validate_objective_coverage(assignment: GeneratedAssignment) -> list[str]:
    """Ensure assignment tasks collectively cover each declared learning objective."""
    errors: list[str] = []
    combined_task_text = " ".join(
        f"{t.title} {t.prompt} {' '.join(t.expected_solution_points)}"
        for t in assignment.tasks
    )
    task_tokens = _domain_terms(combined_task_text)
    if not task_tokens:
        return errors

    for idx, objective in enumerate(assignment.learning_objectives):
        obj_terms = _domain_terms(objective)
        if not obj_terms:
            continue
        missing = sorted(t for t in obj_terms if not _term_stem_match(t, task_tokens))
        # Flag when an objective has concrete domain terms and a majority (or any
        # distinct key term in a short objective) is completely absent from tasks.
        if missing and len(missing) >= max(1, (len(obj_terms) + 1) // 2):
            errors.append(
                f"Learning objective {idx + 1} ({objective!r}) is not covered by the assignment tasks "
                f"(missing concepts: {', '.join(missing[:4])})."
            )
    return errors


def validate_task(task: AssignmentTask, chunks: list[SourceChunk], *, language: str = "en") -> list[str]:
    """One rewritten task: its sources exist, belong to its topic, and the language is right."""
    topics = {c.chunk_id: c.topic_id for c in chunks}
    errors = [
        f"Unknown chunk_id {cid} or a chunk of another topic."
        for cid in task.source_chunk_ids
        if topics.get(cid) != task.topic_id
    ]
    text = " ".join([task.title, task.prompt, *task.expected_solution_points])
    return errors + validate_language_script(text, language=language, source_text="\n".join(c.content for c in chunks))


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
    errors.extend(validate_objective_coverage(assignment))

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
