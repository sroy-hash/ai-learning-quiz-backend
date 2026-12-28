"""Profile, passwords, learner list, manual quizzes, assignment editing and the worker lock, on a real database."""

import asyncio
import uuid

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.repositories.jobs import recover_stuck_jobs
from app.worker import _keep_lock
from tests import b2_helpers
from tests.b2_helpers import _run, client, make_course, make_org  # noqa: F401
from tests.test_ownership_deletion_grades_usage import _admin, _rows

V1 = "/api/v1"
OLD, NEW = "old-password-1", "new-password-2"


@pytest.fixture(autouse=True)
def _real_ip(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(client._transport, "client", ("127.0.0.1", 50000))  # login stores the IP address


def _user(role: str = "learner") -> tuple[uuid.UUID, str, dict]:
    uid = uuid.uuid4()
    email = f"{uid.hex}@example.com"
    _run([("INSERT INTO users (id, email, password_hash, full_name, role) VALUES (:i, :e, :p, 'Old Name', :r)",
           {"i": uid, "e": email, "p": hash_password(OLD), "r": role})])
    b2_helpers._created_users.append(uid)
    return uid, email, {"Authorization": f"Bearer {create_access_token(uid, role)}"}


def _login(client, email: str, password: str):  # noqa: F811
    return client.post(f"{V1}/auth/login", json={"email": email, "password": password})


def test_profile_and_password_change(client) -> None:  # noqa: F811
    _, email, h = _user()
    assert client.patch(f"{V1}/auth/me", json={"name": "  New Name "}, headers=h).json()["user"]["name"] == "New Name"
    assert client.patch(f"{V1}/auth/me", json={"name": "Xx", "role": "admin"}, headers=h).status_code == 422

    other_device = _login(client, email, OLD).json()["refresh_token"]
    url = f"{V1}/auth/change-password"
    wrong = {"current_password": "nope", "new_password": NEW}
    assert client.post(url, json=wrong, headers=h).status_code == 400
    assert client.post(url, json={"current_password": OLD, "new_password": "short"}, headers=h).status_code == 422
    changed = client.post(url, json={"current_password": OLD, "new_password": NEW}, headers=h)
    assert changed.status_code == 200, changed.text

    refresh = f"{V1}/auth/refresh"
    assert client.post(refresh, json={"refresh_token": other_device}).status_code == 401
    assert client.post(refresh, json={"refresh_token": changed.json()["refresh_token"]}).status_code == 200
    assert _login(client, email, OLD).status_code == 401
    assert _login(client, email, NEW).status_code == 200


def test_admin_reset_link_works_once_and_respects_roles(client) -> None:  # noqa: F811
    admin = _admin()
    uid, email, h = _user()
    issue, use = f"{V1}/users/{uid}/password-reset", f"{V1}/auth/reset-password"
    assert client.post(issue, headers=h).status_code == 403
    assert client.post(issue, headers=_user("trainer")[2]).status_code == 403
    assert client.post(f"{V1}/users/{_user('admin')[0]}/password-reset", headers=admin).status_code == 403

    token = client.post(issue, headers=admin).json()["reset_token"]
    assert client.get(f"{V1}/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    access = h["Authorization"].removeprefix("Bearer ")
    for bad in ("junk", access):
        assert client.post(use, json={"token": bad, "password": NEW}).status_code == 400
    assert client.post(use, json={"token": token, "password": NEW}).status_code == 204
    assert _login(client, email, NEW).status_code == 200
    assert client.post(use, json={"token": token, "password": "another-pass-3"}).status_code == 400

    # A link made for a learner must not open the account after a promotion.
    token = client.post(issue, headers=admin).json()["reset_token"]
    _run([("UPDATE users SET role = 'admin' WHERE id = :i", {"i": uid})])
    assert client.post(use, json={"token": token, "password": OLD}).status_code == 400


def test_trainer_finds_active_learners_only(client) -> None:  # noqa: F811
    a = make_org()
    uid, email, _ = _user()
    url = f"{V1}/learners"
    found = client.get(url, params={"q": email}, headers=a["trainer"]).json()
    assert found["items"] == [{"id": str(uid), "full_name": "Old Name", "email": email}]
    trainer_mail = f"{a['trainer_id'].hex}@example.com"
    assert client.get(url, params={"q": trainer_mail}, headers=a["trainer"]).json()["total"] == 0
    _run([("UPDATE users SET is_active = false WHERE id = :i", {"i": uid})])
    assert client.get(url, params={"q": email}, headers=a["trainer"]).json()["total"] == 0
    assert client.get(url, headers=a["learner"]).status_code == 403


def test_hand_written_quiz_can_be_published(client) -> None:  # noqa: F811
    a, b = make_org(), make_org()
    url = f"{V1}/courses/{make_course(client, a)}/quizzes"
    assert client.post(url, json={"title": "Mine"}, headers=b["trainer"]).status_code == 403
    assert client.post(url, json={"title": "Mine"}, headers=a["learner"]).status_code == 403
    assert client.post(url, json={"title": " "}, headers=a["trainer"]).status_code == 422
    made = client.post(url, json={"title": "Mine", "time_limit_minutes": 5}, headers=a["trainer"])
    assert made.status_code == 201, made.text
    assert (made.json()["status"], made.json()["questions"]) == ("draft", [])
    quiz = f"{V1}/quizzes/{made.json()['id']}"
    assert client.post(f"{quiz}/publish", headers=a["trainer"]).status_code == 422
    question = {"type": "fill_blank", "text": "2 + 2 = ___", "accepted_answers": ["4"]}
    assert client.post(f"{quiz}/questions", json=question, headers=a["trainer"]).status_code == 201
    assert client.post(f"{quiz}/publish", headers=a["trainer"]).json()["status"] == "published"


def test_assignment_edit_unpublish_delete(client) -> None:  # noqa: F811
    a, b = make_org(), make_org()
    course, aid = make_course(client, a), uuid.uuid4()
    _run([
        ("INSERT INTO assignments (id, course_id, title, instructions, tasks, created_by) "
         "VALUES (:i, :c, 'Essay', 'Write', '[]', :u)", {"i": aid, "c": course, "u": a["trainer_id"]}),
        ("INSERT INTO assignment_criteria (assignment_id, position, name, max_marks) VALUES (:a, 1, 'Old', 4)",
         {"a": aid}),
    ])
    url, h = f"{V1}/assignments/{aid}", a["trainer"]
    for call in (
        client.patch(url, json={"title": "X"}, headers=b["trainer"]),
        client.post(f"{url}/unpublish", headers=b["trainer"]),
        client.delete(url, headers=b["trainer"]),
        client.delete(url, headers=a["learner"]),
    ):
        assert call.status_code == 403

    twice = [{"name": "Depth", "max_marks": 1}, {"name": "depth", "max_marks": 2}]
    for bad in ({"title": None}, {"criteria": []}, {"criteria": twice}, {"status": "published"}):
        assert client.patch(url, json=bad, headers=h).status_code == 422, bad
    new = [{"name": "Clarity", "max_marks": 2.5}, {"name": "Depth", "description": "Detail", "max_marks": 6}]
    saved = client.patch(url, json={"title": "Report", "criteria": new}, headers=h)
    assert saved.status_code == 200, saved.text
    assert (saved.json()["title"], saved.json()["instructions"]) == ("Report", "Write")
    assert [(c["position"], c["name"], c["max_marks"]) for c in saved.json()["criteria"]] == [
        (1, "Clarity", 2.5), (2, "Depth", 6),
    ]

    client.post(f"{url}/publish", headers=h)
    assert client.patch(url, json={"title": "Late change"}, headers=h).status_code == 409
    due = client.patch(url, json={"due_at": "2030-01-01T00:00:00Z"}, headers=h)
    assert due.status_code == 200 and due.json()["due_at"].startswith("2030-01-01")
    assert client.patch(url, json={"due_at": None}, headers=h).json()["due_at"] is None
    assert client.post(f"{url}/unpublish", headers=h).json()["status"] == "draft"
    assert client.post(f"{url}/unpublish", headers=h).status_code == 409

    client.post(f"{url}/publish", headers=h)
    assert client.post(f"{url}/submissions", json={"text_answer": "Hi"}, headers=a["learner"]).status_code == 202
    assert client.post(f"{url}/unpublish", headers=h).status_code == 409
    assert client.delete(url, headers=h).status_code == 409
    _run([("DELETE FROM submissions WHERE assignment_id = :a", {"a": aid})])
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(url, headers=h).status_code == 404


def test_long_job_keeps_its_lock_while_an_abandoned_one_is_requeued(client) -> None:  # noqa: F811
    busy, dead = uuid.uuid4(), uuid.uuid4()
    insert = ("INSERT INTO ai_jobs (id, type, status, payload, attempts, locked_by, locked_at, started_at) "
              "VALUES (:i, 'grading', 'running', '{}', 1, :w, now() - interval '11 minutes', now())")
    _run([(insert, {"i": busy, "w": "w1"}), (insert, {"i": dead, "w": "w2"})])

    async def go() -> None:
        engine = create_async_engine(settings.database_url, poolclass=NullPool)
        sessions = async_sessionmaker(engine)
        beat = asyncio.create_task(_keep_lock(busy, "w1", session_factory=sessions, interval=0.05))
        await asyncio.sleep(0.5)
        beat.cancel()
        async with sessions() as session:
            await recover_stuck_jobs(session)
            await session.commit()
        await engine.dispose()

    try:
        asyncio.run(go())
        status = dict(_rows("SELECT id, status FROM ai_jobs WHERE id IN (:a, :b)", {"a": busy, "b": dead}))
        assert status == {busy: "running", dead: "queued"}
    finally:
        _run([("DELETE FROM ai_jobs WHERE id IN (:a, :b)", {"a": busy, "b": dead})])
