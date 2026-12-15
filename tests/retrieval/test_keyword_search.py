import json
from pathlib import Path

import pytest

from app.services.retrieval.retriever import keyword_search, tokenize
from app.services.retrieval.schemas import Chunk

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "sample_chunks.json"


@pytest.fixture(scope="module")
def chunks():
    with open(DATA_FILE, encoding="utf-8") as f:
        return [Chunk.model_validate(item) for item in json.load(f)]


def search(chunks, query, org="org-demo", course="course-genai", **kwargs):
    return keyword_search(query, chunks, org, course, **kwargs)


def ids(results):
    return [r.chunk_id for r in results]


def test_tokenize_drops_filler_and_splits_code_names():
    assert tokenize("What is asyncio.create_task?") == ["asyncio", "create_task"]


def test_exact_terms_find_the_right_chunk(chunks):
    assert ids(search(chunks, "gather create_task")) == ["c03"]


def test_other_organisation_chunk_is_never_returned(chunks):
    # x01 also contains the word "await" but belongs to org-other.
    results = search(chunks, "await")
    assert ids(results) == ["c02"]
    assert "x01" not in ids(results)


def test_other_organisation_sees_only_its_own_chunks(chunks):
    results = search(chunks, "await", org="org-other", course="course-other")
    assert ids(results) == ["x01"]


def test_wrong_course_returns_nothing(chunks):
    assert search(chunks, "await", course="course-other") == []


def test_no_matching_words_returns_empty(chunks):
    assert search(chunks, "football world cup") == []


def test_empty_or_filler_only_query_returns_empty(chunks):
    assert search(chunks, "") == []
    assert search(chunks, "the and of") == []


def test_search_is_case_insensitive(chunks):
    assert ids(search(chunks, "GATHER")) == ["c03"]


def test_ranks_start_at_one_and_scores_go_down(chunks):
    results = search(chunks, "search", top_k=5)
    assert ids(results) == ["c07", "c08"]
    assert [r.keyword_rank for r in results] == [1, 2]
    assert results[0].score >= results[1].score


def test_top_k_limits_the_results(chunks):
    assert ids(search(chunks, "search", top_k=1)) == ["c07"]


def test_invalid_top_k_is_rejected(chunks):
    with pytest.raises(ValueError):
        search(chunks, "search", top_k=0)


def test_missing_page_survives_into_the_citation(chunks):
    results = search(chunks, "injection")
    assert ids(results) == ["c12"]
    assert results[0].page_number is None
    assert results[0].to_citation() == {
        "chunk_id": "c12",
        "document": "guardrails_notes.txt",
        "page": None,
    }


def test_tiny_course_still_returns_a_match():
    only = Chunk(
        id="t1", org_id="o", course_id="c", document_id="d",
        document_name="t.txt", chunk_index=0,
        content="asyncio.gather runs coroutines together",
    )
    assert ids(keyword_search("gather", [only], "o", "c")) == ["t1"]