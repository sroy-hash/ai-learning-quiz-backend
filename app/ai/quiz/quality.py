import math

from app.ai.quiz.schemas import (
    MCQQuestion,
    FillBlankQuestion
)

from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.schemas import GeneratedQuiz


def validate_question_quality(
    question: MCQQuestion | FillBlankQuestion
) -> list[str]:

    errors = []

    if isinstance(question, MCQQuestion):

        normalized_options = [
            option.strip().casefold()
            for option in question.options
        ]

        if any(not option for option in normalized_options):
            errors.append(
                "MCQ options must not be empty."
            )

        if len(set(normalized_options)) != len(normalized_options):
            errors.append(
                "MCQ options must be distinct."
            )

    elif isinstance(question, FillBlankQuestion):

        normalized_answers = [
            answer.strip()
            for answer in question.accepted_answers
        ]

        if any(not answer for answer in normalized_answers):
            errors.append(
                "Accepted answers must not be empty."
            )

        if len(set(normalized_answers)) != len(normalized_answers):
            errors.append(
                "Accepted answers must be distinct."
            )

    return errors


def validate_question_sources(
    question: MCQQuestion | FillBlankQuestion,
    chunks: list[SourceChunk]
) -> list[str]:

    errors = []

    chunk_map = {
        chunk.chunk_id: chunk
        for chunk in chunks
    }

    valid_topic_ids = {
        chunk.topic_id
        for chunk in chunks
    }

    if question.topic_id not in valid_topic_ids:
        errors.append(
            "Question references an invalid topic."
        )

    for chunk_id in question.source_chunk_ids:

        if chunk_id not in chunk_map:
            errors.append(
                f"Unknown source chunk: {chunk_id}"
            )
            continue

        source_chunk = chunk_map[chunk_id]

        if source_chunk.topic_id != question.topic_id:
            errors.append(
                f"Source chunk {chunk_id} belongs to a different topic."
            )

    return errors


def validate_question_counts(
    quiz: GeneratedQuiz,
    mcq_count: int,
    fill_blank_count: int
) -> list[str]:

    errors = []

    actual_mcq_count = sum(
        1 for question in quiz.questions
        if isinstance(question, MCQQuestion)
    )

    actual_fill_blank_count = sum(
        1 for question in quiz.questions
        if isinstance(question, FillBlankQuestion)
    )

    if actual_mcq_count != mcq_count:
        errors.append(
            f"Expected {mcq_count} MCQs, "
            f"received {actual_mcq_count}."
        )

    if actual_fill_blank_count != fill_blank_count:
        errors.append(
            f"Expected {fill_blank_count} fill-in-the-blank questions, "
            f"received {actual_fill_blank_count}."
        )

    return errors


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float]
) -> float:

    if not vector_a or not vector_b:
        raise ValueError("Vectors must not be empty.")

    if len(vector_a) != len(vector_b):
        raise ValueError("Vector dimensions must match.")

    if not all(
        math.isfinite(value)
        for vector in (vector_a, vector_b)
        for value in vector
    ):
        raise ValueError("Vector values must be finite.")

    dot_product = sum(
        a * b
        for a, b in zip(vector_a, vector_b)
    )

    magnitude_a = math.sqrt(
        sum(a * a for a in vector_a)
    )

    magnitude_b = math.sqrt(
        sum(b * b for b in vector_b)
    )

    if magnitude_a == 0 or magnitude_b == 0:
        raise ValueError("Vector magnitude must not be zero.")

    similarity = dot_product / (magnitude_a * magnitude_b)

    return max(-1.0, min(1.0, similarity))


def detect_duplicate_questions(
    new_embeddings: list[list[float]],
    existing_embeddings: list[list[float]],
    threshold: float = 0.90
) -> dict[int, str]:

    if not 0.0 <= threshold <= 1.0:
        raise ValueError(
            "Threshold must be between 0 and 1."
        )

    duplicates = {}

    accepted_embeddings = []

    for index, embedding in enumerate(new_embeddings):

        # Check against existing course questions
        for existing in existing_embeddings:

            similarity = cosine_similarity(
                embedding,
                existing
            )

            if similarity >= threshold:

                duplicates[index] = (
                    "Similar to an existing course question. "
                    f"Similarity: {similarity:.4f}"
                )

                break

        if index in duplicates:
            continue

        # Check against accepted questions in this quiz
        for accepted in accepted_embeddings:

            similarity = cosine_similarity(
                embedding,
                accepted
            )

            if similarity >= threshold:

                duplicates[index] = (
                    "Similar to another generated question. "
                    f"Similarity: {similarity:.4f}"
                )

                break

        if index not in duplicates:
            accepted_embeddings.append(embedding)

    return duplicates