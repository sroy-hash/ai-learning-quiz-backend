"""Creates demo data and prints bearer tokens so you can try the API in Swagger (/docs).

Use it until B1's /auth/login exists. Development only: it writes straight to the database.

    python -m scripts.dev_seed

Safe to run again; each run makes a new organisation. Tokens expire after ACCESS_TOKEN_MINUTES (30).
"""

import asyncio
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.core.security import create_access_token

PEOPLE = [("trainer", "trainer"), ("learner", "learner"), ("learner2", "learner")]


async def main() -> None:
    org = uuid.uuid4()
    engine = create_async_engine(settings.database_url)
    tokens, ids = {}, {}
    async with engine.begin() as db:
        await db.execute(
            text("INSERT INTO organizations (id, name, slug) VALUES (:i, 'Demo Org', :s)"),
            {"i": org, "s": f"demo-{org.hex[:8]}"},
        )
        for name, role in PEOPLE:
            uid = uuid.uuid4()
            await db.execute(
                text("INSERT INTO users (id, email, password_hash, full_name) VALUES (:i, :e, 'not-a-real-hash', :n)"),
                {"i": uid, "e": f"{name}-{uid.hex[:6]}@demo.test", "n": name.title()},
            )
            await db.execute(
                text("INSERT INTO memberships (org_id, user_id, role) VALUES (:o, :u, :r)"),
                {"o": org, "u": uid, "r": role},
            )
            ids[name], tokens[name] = uid, create_access_token(uid, org, role)
        course = uuid.uuid4()
        await db.execute(
            text("INSERT INTO courses (id, org_id, title, created_by) VALUES (:i, :o, 'Demo Python Course', :u)"),
            {"i": course, "o": org, "u": ids["trainer"]},
        )
        # `learner` is enrolled; `learner2` is not, so you can test that learners only see their own courses.
        await db.execute(
            text("INSERT INTO enrollments (org_id, course_id, user_id) VALUES (:o, :c, :u)"),
            {"o": org, "c": course, "u": ids["learner"]},
        )
        quiz = uuid.uuid4()
        await db.execute(
            text("INSERT INTO quizzes (id, org_id, course_id, title, created_by) VALUES (:i, :o, :c, 'Demo Quiz', :u)"),
            {"i": quiz, "o": org, "c": course, "u": ids["trainer"]},
        )
    await engine.dispose()
    print(f"course_id: {course}\nquiz_id:   {quiz}  (draft, no questions yet; stands in for the AI-generated draft)\n")
    for name in tokens:
        print(f"--- {name} (paste into Swagger: Authorize, value only, no 'Bearer ')\n{tokens[name]}\n")


if __name__ == "__main__":
    asyncio.run(main())
