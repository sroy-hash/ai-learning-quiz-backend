import pytest

from app.services.retrieval.schemas import Chunk
from app.services.retrieval.sematic import semantic_search


def make_chunk(chunk_id, embedding, org="org-demo", course="course-genai"):
    return Chunk(
        id=chunk_id,
        org_id=org,
        course_id=course,
        document_id="d1",
        document_name="doc.pdf",
        chunk_index=0,
        page_number=1,
        content="text " + chunk_id,
        embedding=embedding,
    )


CHUNKS = [
    make_chunk("a1", [1, 0, 0]),    # same direction as the query: similarity 1.0
    make_chunk("a2", [3, 4, 0]),    # similarity 3/5 = 0.6
    make_chunk("r1", [0, 1, 0]),    # unrelated: similarity 0.0
    make_chunk("p1", [-1, 0, 0]),   # opposite: similarity -1.0
    make_chunk("o1", [1, 0, 0], org="org-other", course="course-other"),
    make_chunk("n1", None),         # no embedding yet
    make_chunk("z1", [0, 0, 0]),    # all zeros: cannot be compared
]


def embed_one(text):
    return [1, 0, 0]


def search(query="async question", **kwargs):
    return semantic_search(
        query, CHUNKS, "org-demo", "course-genai", embed_one, **kwargs
    )


def ids(results):
    return [r.chunk_id for r in results]


def test_most_similar_chunk_ranks_first():
    assert ids(search()) == ["a1", "a2", "r1", "p1"]


def test_scores_are_cosine_similarity():
    by_id = {r.chunk_id: r.score for r in search()}
    assert by_id["a1"] == pytest.approx(1.0)
    assert by_id["a2"] == pytest.approx(0.6)
    assert by_id["r1"] == pytest.approx(0.0, abs=1e-9)
    assert by_id["p1"] == pytest.approx(-1.0)


def test_only_semantic_rank_is_set():
    results = search()
    assert [r.semantic_rank for r in results] == [1, 2, 3, 4]
    assert all(r.keyword_rank is None for r in results)


def test_other_organisation_chunk_is_never_returned():
    assert "o1" not in ids(search())


def test_wrong_course_returns_nothing():
    assert semantic_search("q", CHUNKS, "org-demo", "course-other", embed_one) == []


def test_chunk_without_embedding_is_skipped():
    assert "n1" not in ids(search())


def test_all_zero_chunk_is_skipped():
    assert "z1" not in ids(search())


def test_all_zero_query_vector_returns_nothing():
    results = semantic_search(
        "q", CHUNKS, "org-demo", "course-genai", lambda text: [0, 0, 0]
    )
    assert results == []


def test_blank_query_returns_nothing_and_does_not_embed():
    calls = []

    def embed(text):
        calls.append(text)
        return [1, 0, 0]

    assert semantic_search("   ", CHUNKS, "org-demo", "course-genai", embed) == []
    assert calls == []


def test_top_k_limits_the_results():
    assert ids(search(top_k=2)) == ["a1", "a2"]


def test_invalid_top_k_is_rejected():
    with pytest.raises(ValueError):
        search(top_k=0)


def test_dimension_mismatch_raises():
    two_numbers = [make_chunk("bad", [1, 0])]
    with pytest.raises(ValueError, match="dimension"):
        semantic_search("q", two_numbers, "org-demo", "course-genai", embed_one)


def test_query_is_embedded_exactly_once():
    calls = []

    def embed(text):
        calls.append(text)
        return [1, 0, 0]

    semantic_search("async question", CHUNKS, "org-demo", "course-genai", embed)
    assert calls == ["async question"]