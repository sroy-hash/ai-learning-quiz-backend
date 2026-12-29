"""Failures the worker explains, retries or closes, on a real database."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.errors import JobRefused, explain, is_temporary
from app.ai.retrieval.repository import ChunkRepository
from app.core.config import settings
from app.models.content import Document, DocumentChunk
from app.models.platform import AiJob
from app.repositories import jobs as repo
from app.worker import process_job
from tests.b2_helpers import client, make_course, make_org  # noqa: F401


def http_error(status: int, body: str = "") -> httpx.HTTPStatusError:
    request = httpx.Request("POST", "http://ai")
    return httpx.HTTPStatusError("failed", request=request, response=httpx.Response(status, text=body, request=request))


@pytest.mark.parametrize(
    ("error", "temporary", "message"),
    [
        (http_error(429), True, "busy"),
        (http_error(429, "insufficient_quota"), False, "no credit"),
        (http_error(503), True, "could not be reached"),
        (httpx.ConnectError("refused"), True, "could not be reached"),
        (http_error(401), False, "refused the server's key"),
        (http_error(404), False, "model of this server was not found"),
        (JobRefused("Choose other topics."), False, "Choose other topics."),
    ],
)
def test_what_a_person_is_told(error: Exception, temporary: bool, message: str) -> None:
    assert is_temporary(error) is temporary
    assert message in explain(error)


def test_unknown_errors_are_left_to_the_log() -> None:
    assert explain(KeyError("secret")) is None


def run(work):
    async def go():
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            return await work(async_sessionmaker(engine, expire_on_commit=False))
        finally:
            await engine.dispose()

    return asyncio.run(go())


def test_lost_jobs_and_failed_documents(client) -> None:  # noqa: F811
    a = make_org()
    course = uuid.UUID(make_course(client, a))

    async def work(sf) -> None:
        async def job(**values) -> AiJob:
            async with sf() as session:
                document = Document(
                    course_id=course, filename="a.txt", mime_type="text/plain", size_bytes=1, storage_path=uuid.uuid4().hex,
                    content_hash=uuid.uuid4().hex, status="processing",
                )
                session.add(document)
                await session.flush()
                row = AiJob(
                    type="ingest", course_id=course, payload={"document_id": str(document.id)}, created_by=a["trainer_id"],
                    **{"status": "running", "attempts": 1, "max_attempts": 3, "locked_at": datetime.now(UTC)} | values,
                )
                session.add(row)
                await session.commit()
                return row

        async def look(row: AiJob) -> tuple[str, str, str | None]:
            async with sf() as session:
                fresh = await session.get(AiJob, row.id)
                document = await session.get(Document, uuid.UUID(row.payload["document_id"]))
                return fresh.status, document.status, fresh.error

        async def handler(error: Exception):
            async def fail(*_):
                raise error

            return {"ingest": fail}

        async def process(row: AiJob, error: Exception, attempt: int = 1) -> tuple[str, str, str | None]:
            await process_job(
                row.id, row.type, row.payload, row.created_by, session_factory=sf, handlers=await handler(error),
                attempt=attempt,
            )
            return await look(row)

        assert (await process(await job(), http_error(503)))[0] == "queued"
        assert await process(await job(), JobRefused("No text.")) == ("failed", "failed", "No text.")
        assert (await process(await job(attempts=3), http_error(503), attempt=3))[:2] == ("failed", "failed")
        # Another worker took it over: the first one's result no longer counts.
        assert (await process(await job(attempts=2), JobRefused("late"), attempt=1))[0] == "running"

        silent = datetime.now(UTC) - timedelta(minutes=9)
        again, last = await job(locked_at=silent), await job(locked_at=silent, attempts=3)
        async with sf() as session:
            assert await repo.recover_stuck_jobs(session, timeout_minutes=3) >= 2
            await session.commit()
        assert (await look(again))[:2] == ("queued", "processing")
        assert await look(last) == ("failed", "failed", repo.STOPPED)
        async with sf() as session:  # leave nothing for other tests to pick up
            await session.execute(update(AiJob).where(AiJob.course_id == course).values(status="cancelled"))
            await session.commit()

    run(work)


def test_keyword_search_needs_only_one_shared_word(client) -> None:  # noqa: F811
    a = make_org()
    course = uuid.UUID(make_course(client, a))

    async def work(sf) -> list[str]:
        async with sf() as session:
            document = Document(
                course_id=course, filename="a.txt", mime_type="text/plain", size_bytes=1, storage_path=uuid.uuid4().hex,
                content_hash="b", status="ready",
            )
            session.add(document)
            await session.flush()
            for n, content in enumerate(("Tuples are immutable sequences.", "Roots need drainage.", "Lists can grow.")):
                session.add(DocumentChunk(
                    document_id=document.id, course_id=course, chunk_index=n, content=content, token_count=5,
                    embedding=[0.1] * 1536,
                ))
            await session.commit()
            hits = await ChunkRepository(session).keyword_search(
                course_id=course, query="Why would somebody call tuples immutable?", limit=5
            )
            return [h.content for h in hits]

    assert run(work) == ["Tuples are immutable sequences."]
