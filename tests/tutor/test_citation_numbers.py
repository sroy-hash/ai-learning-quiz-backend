"""Which [n] is a source, and how sources are numbered for the learner."""

from app.ai.tutor.nodes import extract_and_validate_citations, number_in_order
from app.ai.tutor.schemas import ContextChunk
from app.api.tutor import _reply_kind

CHUNKS = [ContextChunk(chunk_id=str(n), document_name=f"{n}.pdf", content="x") for n in (1, 2, 3)]


def test_an_index_in_code_is_not_a_source() -> None:
    for answer in ("`a[7]` is the eighth item [2].", "The first item is a[0] [2].", "```\nprint(a[5])\n```\nPrints it [2]."):
        citations, errors = extract_and_validate_citations(answer, CHUNKS)
        assert ([c.chunk_id for c in citations], errors) == (["2"], [])
    assert extract_and_validate_citations("Invented [9].", CHUNKS)[1]
    assert extract_and_validate_citations("Invented [0].", CHUNKS)[1]


def test_sources_are_numbered_in_reading_order() -> None:
    assert number_in_order("A [3]. B [1]. C [3], `x[3]`.") == "A [1]. B [2]. C [1], `x[3]`."


def test_the_kind_of_reply() -> None:
    assert _reply_kind("I could not find this in the course material.", []) == "not_found"
    assert _reply_kind("I cannot", ["prompt_injection"]) == "refused"
    assert _reply_kind("Lists are mutable [1].", ["pii_masked"]) == "answer"
