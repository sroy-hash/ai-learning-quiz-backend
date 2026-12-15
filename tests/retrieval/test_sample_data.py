import json
from pathlib import Path

from app.services.retrieval.schemas import Chunk

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "sample_chunks.json"


def load_chunks():
    with open(DATA_FILE, encoding="utf-8") as f:
        return [Chunk.model_validate(item) for item in json.load(f)]


def test_all_chunks_are_valid():
    assert len(load_chunks()) == 14


def test_chunk_ids_are_unique():
    ids = [c.id for c in load_chunks()]
    assert len(ids) == len(set(ids))


def test_some_chunks_have_no_page():
    assert any(c.page_number is None for c in load_chunks())


def test_two_organisations_present():
    assert {c.org_id for c in load_chunks()} == {"org-demo", "org-other"}