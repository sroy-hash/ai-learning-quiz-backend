import pytest

from app.services.retrieval.fusion import reciprocal_rank_fusion
from app.services.retrieval.schemas import RetrievedChunk


def make(chunk_id):
    return RetrievedChunk(
        chunk_id=chunk_id,
        document_id="d1",
        document_name="doc.pdf",
        page_number=1,
        content="text " + chunk_id,
        score=0.0,
    )


def ids(results):
    return [r.chunk_id for r in results]


def test_chunk_in_both_lists_beats_a_single_list_winner():
    # A is rank 1 in keyword only. B is rank 2 in both lists.
    result = reciprocal_rank_fusion([make("A"), make("B")], [make("C"), make("B")])
    assert ids(result)[0] == "B"


def test_scores_match_hand_calculation():
    keyword = [make("A"), make("B"), make("C")]
    semantic = [make("B"), make("D"), make("A")]
    result = reciprocal_rank_fusion(keyword, semantic, k=60)
    assert ids(result) == ["B", "A", "D", "C"]
    by_id = {r.chunk_id: r.score for r in result}
    assert by_id["B"] == pytest.approx(1 / 62 + 1 / 61)
    assert by_id["A"] == pytest.approx(1 / 61 + 1 / 63)
    assert by_id["D"] == pytest.approx(1 / 62)
    assert by_id["C"] == pytest.approx(1 / 63)


def test_ranks_are_recorded_per_search():
    result = reciprocal_rank_fusion([make("A"), make("B")], [make("B")])
    by_id = {r.chunk_id: r for r in result}
    assert by_id["A"].keyword_rank == 1
    assert by_id["A"].semantic_rank is None
    assert by_id["B"].keyword_rank == 2
    assert by_id["B"].semantic_rank == 1


def test_one_list_empty_keeps_the_other_order():
    result = reciprocal_rank_fusion([], [make("X"), make("Y")])
    assert ids(result) == ["X", "Y"]


def test_both_empty_returns_empty():
    assert reciprocal_rank_fusion([], []) == []


def test_duplicate_inside_one_list_counts_once():
    result = reciprocal_rank_fusion([make("A"), make("A"), make("B")], [])
    by_id = {r.chunk_id: r.score for r in result}
    assert by_id["A"] == pytest.approx(1 / 61)
    assert by_id["B"] == pytest.approx(1 / 63)


def test_negative_k_is_rejected():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([make("A")], [], k=-1)


def test_input_chunks_are_not_modified():
    keyword = [make("A")]
    reciprocal_rank_fusion(keyword, [make("A")])
    assert keyword[0].keyword_rank is None
    assert keyword[0].score == 0.0