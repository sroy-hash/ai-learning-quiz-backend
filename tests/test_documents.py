from pathlib import Path

from app.core.config import settings
from tests.b2_helpers import _run, client, make_course, make_org  # noqa: F401


def test_upload_validate_retry_delete(client, monkeypatch) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    url = f"/api/v1/courses/{cid}/documents"

    def post(name: str, data: bytes):
        return client.post(url, files={"file": (name, data)}, headers=a["trainer"])

    assert post("x.exe", b"MZ").status_code == 415
    assert post("fake.pdf", b"not a pdf").status_code == 415
    ok = post("../../notes.md", b"# hello")
    assert ok.status_code == 202, ok.text
    doc = ok.json()["document"]
    assert doc["status"] == "uploaded" and doc["filename"] == "notes.md"
    stored = list(Path(settings.upload_dir).rglob("*.md"))
    assert len(stored) == 1 and stored[0].name != "notes.md"

    # Duplicate content in the same course is rejected with 409 (content_hash UNIQUE)
    assert post("copy.md", b"# hello").status_code == 409

    one = f"/api/v1/documents/{doc['id']}"
    assert client.get(one, headers=a["learner"]).status_code == 403
    assert client.post(f"{one}/retry", headers=a["trainer"]).status_code == 409
    _run([("UPDATE documents SET status='failed', error_message='simulated failure' WHERE id=:i", {"i": doc["id"]})])
    assert client.post(f"{one}/retry", headers=a["trainer"]).status_code == 202
    assert client.get(f"{one}/chunks", headers=a["trainer"]).json()["total"] == 0

    async def no_provider(*_args, **_kwargs):
        raise RuntimeError("embedding provider is down")

    monkeypatch.setattr("app.ai.llm.embed", no_provider)
    search = client.post(f"/api/v1/courses/{cid}/search", json={"query": "x"}, headers=a["trainer"])
    assert search.status_code == 502
    assert client.delete(one, headers=a["trainer"]).status_code == 204
    assert not stored[0].exists()


def test_size_limit(client, monkeypatch) -> None:  # noqa: F811
    a = make_org()
    cid = make_course(client, a)
    monkeypatch.setattr(settings, "max_upload_bytes", 10)
    r = client.post(f"/api/v1/courses/{cid}/documents", files={"file": ("a.txt", b"x" * 11)}, headers=a["trainer"])
    assert r.status_code == 413
