from __future__ import annotations

import pytest
from pydantic import ValidationError

import app.ai.retrieval as retrieval_pkg
from app.ai.retrieval import RetrievalSettings


def test_retrieval_settings_reads_env_and_validates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RETRIEVE_TOP_K", "30")
    monkeypatch.setenv("CONTEXT_TOP_N", "8")
    monkeypatch.setenv("RRF_K", "45")

    settings = RetrievalSettings()
    assert settings.retrieve_top_k == 30
    assert settings.context_top_n == 8
    assert settings.rrf_k == 45

    with pytest.raises(ValidationError):
        RetrievalSettings(min_dense_score=1.5)


def test_package_exports_complete() -> None:
    for name in retrieval_pkg.__all__:
        assert hasattr(retrieval_pkg, name)
