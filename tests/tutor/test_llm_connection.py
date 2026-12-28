"""Connection test: tutor adapter + AI1's real llm module, with no network.

A fake provider adapter is plugged into the llm module's own seam, so the
real chat() function and the real usage logging run. Skipped automatically
when app.ai.llm is not available (for example in CI).
"""
import asyncio
import importlib
import os

import pytest

pytest.importorskip("app.ai.llm")

from app.ai.llm import ChatResult  # noqa: E402
from app.ai.llm.base import LLMAdapter  # noqa: E402
from app.ai.tutor.dependencies import LLMUnavailableError, make_llm  # noqa: E402

client = importlib.import_module("app.ai.llm.client")
usage = importlib.import_module("app.ai.llm.usage")

MESSAGES = [
    {"role": "system", "content": "rules"},
    {"role": "user", "content": "What is gather?"},
]


class FakeAdapter(LLMAdapter):
    name = "fake"

    def __init__(self, text="gather runs coroutines [1]", error=None):
        self.text = text
        self.error = error
        self.seen = []

    async def chat(self, messages, *, model, response_model=None, temperature=0.0):
        self.seen.append({"messages": messages, "temperature": temperature})
        if self.error is not None:
            raise self.error
        return ChatResult(
            text=self.text, model=model, duration_ms=5,
            prompt_tokens=11, completion_tokens=4,
        )

    async def embed(self, texts, *, model):
        raise NotImplementedError


@pytest.fixture
def records(monkeypatch):
    collected = []
    monkeypatch.setattr(usage, "_sink", collected.append)
    return collected


def plug_in(monkeypatch, adapter):
    monkeypatch.setattr(client, "_adapter_instance", adapter)


def test_tutor_reaches_the_real_chat_function(monkeypatch, records):
    adapter = FakeAdapter()
    plug_in(monkeypatch, adapter)
    answer = asyncio.run(make_llm("course-demo")(MESSAGES))
    assert answer == "gather runs coroutines [1]"
    assert [m.role for m in adapter.seen[0]["messages"]] == ["system", "user"]
    assert adapter.seen[0]["temperature"] == 0.0


def test_usage_is_logged_for_the_right_course(monkeypatch, records):
    plug_in(monkeypatch, FakeAdapter())
    asyncio.run(make_llm("course-demo")(MESSAGES))
    assert len(records) == 1
    record = records[0]
    assert record.call_type == "chat"
    assert record.caller == "tutor"
    assert record.course_id == "course-demo"
    assert record.prompt_tokens == 11
    assert record.success is True


def test_provider_failure_is_clean_and_still_logged(monkeypatch, records):
    plug_in(monkeypatch, FakeAdapter(error=RuntimeError("boom")))
    with pytest.raises(LLMUnavailableError):
        asyncio.run(make_llm("course-demo")(MESSAGES))
    assert len(records) == 1
    assert records[0].success is False
    assert records[0].course_id == "course-demo"


@pytest.mark.skipif(
    os.environ.get("RUN_REAL_LLM_TESTS") != "1",
    reason="Calls the real model. Run manually with RUN_REAL_LLM_TESTS=1.",
)
def test_real_model_round_trip():
    messages = [{"role": "user", "content": "Reply with exactly: pong"}]
    answer = asyncio.run(make_llm("org-demo")(messages))
    assert "pong" in answer.lower()