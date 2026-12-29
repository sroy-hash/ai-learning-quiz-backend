"""Create the demo database from scratch: accounts, one course, a quiz with attempts, a graded assignment.

    python -m scripts.demo_data --reset

It works on its own database (default ``ai_learning_demo``) on the server of ``DATABASE_URL``, so
other data is never touched. It refuses to run outside local development. The documents are read
by the real AI worker code, so the AI provider from ``.env`` must be running.
"""

import argparse
import asyncio
import json
import logging
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings

SEED = Path(__file__).resolve().parent.parent / "seed"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "db"}
PASSWORD = "Demo-Password-1"  # development only, see the check in main()
PEOPLE = [
    ("superadmin@example.com", "Demo Super Admin", "super_admin"),
    ("admin@example.com", "Demo Admin", "admin"),
    ("trainer@example.com", "Demo Trainer", "trainer"),
    ("learner1@example.com", "Demo Learner One", "learner"),
    ("learner2@example.com", "Demo Learner Two", "learner"),
    ("learner3@example.com", "Demo Learner Three", "learner"),
]


async def recreate_database(url) -> None:
    server = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with server.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        await connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    await server.dispose()


async def add_people() -> dict[str, UUID]:
    from app.core.database import SessionFactory
    from app.core.security import hash_password
    from app.models.accounts import User

    async with SessionFactory() as session:
        users = [User(email=e, full_name=n, role=r, password_hash=hash_password(PASSWORD)) for e, n, r in PEOPLE]
        session.add_all(users)
        await session.commit()
        return {u.email: u.id for u in users}


async def run_waiting_jobs() -> None:
    """Do what the worker does until no job is left. Stops at the first job that fails."""
    from app.core.database import SessionFactory
    from app.models.platform import AiJob
    from app.repositories import jobs
    from app.worker import process_job

    while True:
        async with SessionFactory() as session:
            job = await jobs.claim_next_job(session, worker_id="demo-data")
            if job is None:
                return
            claimed = (job.id, job.type, dict(job.payload), job.created_by)
            await session.commit()
        started = time.monotonic()
        await process_job(*claimed)
        async with SessionFactory() as session:
            done = await session.get(AiJob, claimed[0])
            if done is None or done.status != "succeeded":
                raise SystemExit(f"AI job '{claimed[1]}' failed. Is the AI provider from .env running?")
        print(f"  {claimed[1]}: {time.monotonic() - started:.0f} s", flush=True)


async def add_assignment(data: dict, course_id: str, topics: list[dict], trainer: UUID) -> str:
    """There is no endpoint for an assignment without AI, so this one writes the rows itself."""
    from app.core.database import SessionFactory
    from app.models.assignments import Assignment, AssignmentCriterion

    async with SessionFactory() as session:
        assignment = Assignment(
            id=uuid4(), course_id=UUID(course_id), title=data["title"], instructions=data["instructions"],
            tasks=[{k: v for k, v in t.items() if k != "topic"} | topics[t["topic"]] for t in data["tasks"]],
            model_answer=data["model_answer"], status="draft", created_by=trainer,
            due_at=datetime.now(UTC) + timedelta(days=14),
        )
        session.add(assignment)
        await session.flush()
        session.add_all(
            AssignmentCriterion(assignment_id=assignment.id, position=i, **c)
            for i, c in enumerate(data["criteria"], start=1)
        )
        await session.commit()
        return str(assignment.id)


async def fill() -> None:
    import httpx

    from app.main import app

    data = json.loads((SEED / "demo.json").read_text())
    people = await add_people()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://demo/api/v1") as client:

        async def login(email: str) -> dict[str, str]:
            answer = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
            answer.raise_for_status()
            return {"Authorization": f"Bearer {answer.json()['access_token']}"}

        async def call(method: str, path: str, who: dict[str, str], **kwargs):
            answer = await client.request(method, path, headers=who, **kwargs)
            if answer.is_error:
                raise SystemExit(f"{method} {path}: {answer.status_code} {answer.text}")
            return answer.json() if answer.content else None

        trainer = await login("trainer@example.com")
        course = (await call("POST", "/courses", trainer, json=data["course"]))["id"]
        learners = [str(people[e]) for e, _, r in PEOPLE if r == "learner"]
        await call("POST", f"/courses/{course}/enrollments", trainer, json={"user_ids": learners})

        topics, documents = [], []
        for topic in data["topics"]:
            made = await call("POST", f"/courses/{course}/topics", trainer, json={"title": topic["title"]})
            topics.append(made["id"])
            file = SEED / "material" / topic["file"]
            uploaded = await call(
                "POST", f"/courses/{course}/documents", trainer,
                files={"file": (file.name, file.read_bytes(), "text/markdown")}, data={"topic_id": made["id"]},
            )
            documents.append(uploaded["document"]["id"])
        print("The AI reads the documents:", flush=True)
        await run_waiting_jobs()

        quiz = data["quiz"]
        details = {"title": quiz["title"], "description": quiz["description"], "time_limit_minutes": 15}
        quiz_id = (await call("POST", f"/courses/{course}/quizzes", trainer, json=details))["id"]
        for question in quiz["questions"]:
            body = {k: v for k, v in question.items() if k != "topic"}
            body["topic_id"] = topics[question["topic"]]
            await call("POST", f"/quizzes/{quiz_id}/questions", trainer, json=body)
        await call("POST", f"/quizzes/{quiz_id}/publish", trainer)

        by_text = {q["text"]: (i, q) for i, q in enumerate(quiz["questions"])}
        for email, wrong in quiz["wrong_answers"].items():
            learner = await login(email)
            attempt = await call("POST", f"/quizzes/{quiz_id}/attempts", learner)
            answers = []
            for shown in attempt["questions"]:
                index, question = by_text[shown["text"]]
                if question["type"] == "mcq":
                    choice = question["correct_index"]
                    answer = {"selected_index": (choice + 1) % 4 if index in wrong else choice}
                else:
                    answer = {"text": "not sure" if index in wrong else question["accepted_answers"][0]}
                answers.append({"question_id": shown["id"], **answer})
            await call("PUT", f"/attempts/{attempt['id']}/answers", learner, json={"answers": answers})
            await call("POST", f"/attempts/{attempt['id']}/submit", learner)

        work = data["assignment"]
        sources = []
        for topic_id, document in zip(topics, documents, strict=True):
            chunks = (await call("GET", f"/documents/{document}/chunks", trainer))["items"]
            sources.append({"topic_id": topic_id, "source_chunk_ids": [c["id"] for c in chunks]})
        assignment = await add_assignment(work, course, sources, people["trainer@example.com"])
        await call("POST", f"/assignments/{assignment}/publish", trainer)
        handed_in = work["submission"]
        learner = await login(handed_in["learner"])
        await call("POST", f"/assignments/{assignment}/submissions", learner, json={"text_answer": handed_in["text"]})
        print("The AI suggests marks for the submission:", flush=True)
        await run_waiting_jobs()
        row = (await call("GET", f"/assignments/{assignment}/submissions", trainer))["items"][0]
        criteria = (await call("GET", f"/assignments/{assignment}", trainer))["criteria"]
        scores = [
            {"criterion_id": c["id"], "final_score": s, "comment": note}
            for c, s, note in zip(criteria, handed_in["scores"], handed_in["comments"], strict=True)
        ]
        await call(
            "PATCH", f"/submissions/{row['id']}/grade", trainer,
            json={"scores": scores, "feedback": handed_in["feedback"]},
        )

        for case in data["eval_cases"]:
            body = {"question": case["q"], "reference_answer": case["a"]}
            await call("POST", f"/courses/{course}/eval-cases", trainer, json=body)


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the demo database from scratch.")
    parser.add_argument("--reset", action="store_true", help="delete the demo database first (required)")
    parser.add_argument("--database", default="ai_learning_demo", help="must have 'demo' in its name")
    parser.add_argument("--print-url", action="store_true", help="only print the DATABASE_URL of the demo database")
    args = parser.parse_args()

    url = make_url(settings.database_url).set(database=args.database)
    if not settings.is_local_dev or url.host not in LOCAL_HOSTS:
        raise SystemExit("Refused: demo data is only for local development (ENVIRONMENT=dev and a local database).")
    if "demo" not in args.database or not args.database.replace("_", "").isalnum():
        raise SystemExit("Refused: the database name must contain 'demo', so real data cannot be deleted by mistake.")
    if args.print_url:
        print(url.render_as_string(hide_password=False))
        return
    if not args.reset:
        raise SystemExit(f"This deletes and recreates the database '{args.database}'. Add --reset to do it.")

    # Everything imported from here on uses the demo database.
    settings.database_url = os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    settings.rate_limit_per_minute = 100_000
    logging.disable(logging.INFO)
    started = time.monotonic()
    asyncio.run(recreate_database(url))

    from alembic import command
    from alembic.config import Config

    migrations = Config()  # without the file, so Alembic does not replace the logging setup
    migrations.set_main_option("script_location", str(SEED.parent / "migrations"))
    command.upgrade(migrations, "head")
    asyncio.run(fill())

    print(f"\nDemo data is ready in '{args.database}' after {time.monotonic() - started:.0f} s.")
    print(f"Start the API and the worker with this database. Password of every account: {PASSWORD}")
    for email, _, role in PEOPLE:
        print(f"  {role:11} {email}")


if __name__ == "__main__":
    main()
