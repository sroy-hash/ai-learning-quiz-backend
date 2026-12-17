import pytest

from app.ai.tutor.schemas import (
    ChatMessage,
    Citation,
    CitationsEvent,
    ContextChunk,
    DoneEvent,
    TokenEvent,
    citations_as_json,
)


def make_chunk(page=6):
    return ContextChunk(
        chunk_id="c03",
        document_name="asyncio_notes.pdf",
        page_number=page,
        content="gather runs several coroutines at once.",
    )


def test_chunk_converts_to_citation():
    assert make_chunk().to_citation() == Citation(
        chunk_id="c03", document="asyncio_notes.pdf", page=6
    )


def test_citation_page_can_be_missing():
    assert make_chunk(page=None).to_citation().page is None


def test_citations_serialise_to_the_database_format():
    assert citations_as_json([make_chunk().to_citation()]) == [
        {"chunk_id": "c03", "document": "asyncio_notes.pdf", "page": 6}
    ]


def test_events_carry_their_type():
    assert TokenEvent(text="Hello").type == "token"
    assert CitationsEvent(citations=[]).type == "citations"
    assert DoneEvent().type == "done"


def test_message_role_must_be_user_or_assistant():
    with pytest.raises(ValueError):
        ChatMessage(role="system", content="hi")