from app.services.retrieval.schemas import RetrievalMode, RetrievedChunk


def make_chunk(page=4):
    return RetrievedChunk(
        chunk_id="c1",
        document_id="d1",
        document_name="asyncio_notes.pdf",
        page_number=page,
        content="await pauses a coroutine.",
        score=0.03,
    )


def test_mode_from_string():
    assert RetrievalMode("hybrid") is RetrievalMode.HYBRID


def test_citation_has_expected_keys():
    assert make_chunk().to_citation() == {
        "chunk_id": "c1",
        "document": "asyncio_notes.pdf",
        "page": 4,
    }


def test_page_can_be_missing():
    assert make_chunk(page=None).to_citation()["page"] is None