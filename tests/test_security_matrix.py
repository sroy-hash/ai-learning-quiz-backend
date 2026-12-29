"""Every API address, tried by people who have no right to it. A new address is tested without changing this file."""

import base64
import json
import uuid

import pytest

from app.core.config import settings
from app.core.openapi_examples import EXAMPLES
from app.main import app
from tests.b2_helpers import _run, client, make_course, make_org  # noqa: F401

V1 = "/api/v1"
PUBLIC = {
    "GET /health", "POST /auth/login", "POST /auth/refresh", "POST /auth/forgot-password",
    "POST /auth/reset-password", "POST /auth/accept-invite",
}
# Lists and settings of the person who asks. They name nobody else's data in their address.
OWN = {
    "POST /auth/logout", "GET /auth/me", "PATCH /auth/me", "POST /auth/change-password", "GET /courses",
    "GET /me/attempts", "GET /me/progress", "GET /workspace",
}
TRAINER_ONLY_OWN = {"POST /courses", "GET /learners"}
# What a learner may open in a course they are enrolled in.
ENROLLED = {
    "GET /courses/{course_id}", "GET /courses/{course_id}/topics", "GET /courses/{course_id}/quizzes",
    "POST /quizzes/{quiz_id}/attempts", "PUT /attempts/{attempt_id}/answers",
    "POST /attempts/{attempt_id}/submit", "GET /attempts/{attempt_id}", "GET /courses/{course_id}/assignments",
    "GET /assignments/{assignment_id}", "POST /assignments/{assignment_id}/submissions",
    "POST /assignments/{assignment_id}/submissions/file", "GET /assignments/{assignment_id}/my-submission",
    "GET /submissions/{submission_id}/file", "POST /courses/{course_id}/tutor/conversations",
    "GET /courses/{course_id}/tutor/conversations", "GET /tutor/conversations/{conversation_id}",
    "DELETE /tutor/conversations/{conversation_id}", "POST /tutor/conversations/{conversation_id}/messages",
    "GET /jobs/{job_id}",
}


def _routes() -> list[tuple[str, str, dict]]:
    """(method, address, request body) of everything in the API description."""
    found = []
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            content = operation.get("requestBody", {}).get("content", {})
            request: dict = {}
            if "application/json" in content:
                name = content["application/json"]["schema"].get("$ref", "").rsplit("/", 1)[-1]
                request = {"json": EXAMPLES.get(name, {})}
            elif content:
                request = {"files": {"file": ("a.md", b"# A\n\nSome text to read.", "text/markdown")}}
            found.append((method.upper(), path.removeprefix(V1), request))
    return found


@pytest.fixture
def world(client, monkeypatch):  # noqa: F811
    """One course with one of everything, and people who do not belong to it."""
    monkeypatch.setattr(settings, "rate_limit_per_minute", 10_000)
    monkeypatch.setattr(settings, "ai_rate_limit_per_minute", 10_000)
    a = make_org()
    course = make_course(client, a)
    ids = {name: uuid.uuid4() for name in (
        "topic_id", "document_id", "quiz_id", "question_id", "attempt_id", "assignment_id", "submission_id",
        "conversation_id", "job_id", "case_id", "run_id", "invitation_id",
    )}
    ids |= {"course_id": uuid.UUID(course), "user_id": a["learner_id"], "number": 1}
    p = ids | {"trainer": a["trainer_id"], "mail": f"{uuid.uuid4().hex}@example.com"}
    rows = [
        "INSERT INTO topics (id, course_id, title, position) VALUES (:topic_id, :course_id, 'T', 1)",
        "INSERT INTO documents (id, course_id, filename, mime_type, storage_path, content_hash, size_bytes, status) "
        "VALUES (:document_id, :course_id, 'a.md', 'text/markdown', :mail, :mail, 5, 'ready')",
        "INSERT INTO quizzes (id, course_id, title, created_by, status, published_at) "
        "VALUES (:quiz_id, :course_id, 'Q', :trainer, 'published', now())",
        "INSERT INTO questions (id, quiz_id, course_id, position, type, text, options, correct_index) VALUES "
        "(:question_id, :quiz_id, :course_id, 1, 'mcq', 'Which?', '[\"a\", \"b\", \"c\", \"d\"]', 1)",
        "INSERT INTO attempts (id, quiz_id, user_id, question_order) "
        "VALUES (:attempt_id, :quiz_id, :user_id, jsonb_build_array(CAST(:question_id AS uuid)))",
        "INSERT INTO assignments (id, course_id, title, instructions, created_by, status, tasks) VALUES "
        "(:assignment_id, :course_id, 'A', 'Do it', :trainer, 'published', "
        "'[{\"title\": \"t\", \"prompt\": \"p\", \"expected_solution_points\": [\"SECRET-POINT\"]}]')",
        "INSERT INTO submissions (id, assignment_id, user_id, text_answer) "
        "VALUES (:submission_id, :assignment_id, :user_id, 'x')",
        "INSERT INTO tutor_conversations (id, course_id, user_id) VALUES (:conversation_id, :course_id, :user_id)",
        "INSERT INTO ai_jobs (id, type, payload, course_id, created_by, status) "
        "VALUES (:job_id, 'quiz_generation', '{}', :course_id, :trainer, 'succeeded')",
        "INSERT INTO eval_cases (id, course_id, question, reference_answer) VALUES (:case_id, :course_id, 'q', 'r')",
        "INSERT INTO evaluation_runs (id, course_id) VALUES (:run_id, :course_id)",
        "INSERT INTO invitations (id, email, role, token_hash, expires_at, invited_by) "
        "VALUES (:invitation_id, :mail, 'learner', :mail, now() + interval '1 day', :trainer)",
    ]
    _run([(sql, {k: v for k, v in p.items() if f":{k}" in sql}) for sql in rows])
    yield a, ids
    _run([("DELETE FROM ai_jobs WHERE id = :job_id", {"job_id": ids["job_id"]}),
          ("DELETE FROM invitations WHERE id = :i", {"i": ids["invitation_id"]})])


def _try_all(client, ids: dict, headers: dict, skip: set[str], expected: set[int]) -> list[str]:  # noqa: F811
    wrong = []
    for method, path, request in _routes():
        if f"{method} {path}" in skip:
            continue
        answer = client.request(method, V1 + path.format(**ids), headers=headers, **request)
        if answer.status_code not in expected:
            wrong.append(f"{method} {path}: {answer.status_code} {answer.text[:120]}")
    return wrong


def test_nothing_opens_without_a_login(client, world) -> None:  # noqa: F811
    _, ids = world
    assert _try_all(client, ids, {}, PUBLIC, {401}) == []


def test_people_outside_a_course_reach_nothing_of_it(client, world) -> None:  # noqa: F811
    _, ids = world
    other = make_org()
    assert _try_all(client, ids, other["trainer"], PUBLIC | OWN | TRAINER_ONLY_OWN, {403, 404}) == []
    assert _try_all(client, ids, other["learner"], PUBLIC | OWN, {403, 404}) == []


def test_an_enrolled_learner_reaches_no_staff_function(client, world) -> None:  # noqa: F811
    a, ids = world
    assert _try_all(client, ids, a["learner"], PUBLIC | OWN | ENROLLED, {403, 404}) == []


def test_the_trainer_of_the_course_does_get_in(client, world) -> None:  # noqa: F811
    """The refusals above mean something only if the same addresses work for the right person."""
    a, ids = world
    personal = {  # belongs to the learner, or there is no file in this small world
        "GET /submissions/{submission_id}/file", "GET /assignments/{assignment_id}/my-submission",
        "GET /tutor/conversations/{conversation_id}", "GET /courses/{course_id}/tutor/conversations",
        "GET /me/attempts", "GET /me/progress",
    }
    admin = {"GET /users", "GET /invitations", "GET /analytics/usage", "GET /evaluations", "GET /evaluations/{run_id}"}
    skip = personal | admin | {f"{m} {p}" for m, p, _ in _routes() if m != "GET"}
    assert _try_all(client, ids, a["trainer"], skip, {200}) == []


def test_a_learner_never_receives_the_solutions_early(client, world) -> None:  # noqa: F811
    a, ids = world
    for path in ("/attempts/{attempt_id}", "/assignments/{assignment_id}", "/workspace"):
        seen = client.get(V1 + path.format(**ids), headers=a["learner"])
        assert seen.status_code == 200, seen.text
        assert "SECRET-POINT" not in seen.text
        questions = seen.json().get("questions") or []
        assert all(q.get("correct_index") is None and not q.get("accepted_answers") for q in questions)
        assert '"correct_index":1' not in seen.text.replace(" ", "")
    # A classmate cannot open or change the attempt either.
    classmate = {"c": ids["course_id"], "u": a["learner2_id"]}
    _run([("INSERT INTO enrollments (course_id, user_id) VALUES (:c, :u)", classmate)])
    for method, path in (
        ("GET", "/attempts/{attempt_id}"), ("POST", "/attempts/{attempt_id}/submit"),
        ("GET", "/submissions/{submission_id}/file"), ("GET", "/tutor/conversations/{conversation_id}"),
    ):
        answer = client.request(method, V1 + path.format(**ids), headers=a["learner2"])
        assert answer.status_code in (403, 404), (path, answer.status_code)


def test_changed_tokens_are_refused(client, world) -> None:  # noqa: F811
    a, _ = world
    head, body, signature = a["learner"]["Authorization"].removeprefix("Bearer ").split(".")

    def part(data: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    forged = part(claims | {"role": "super_admin"})
    for token in (
        f"{head}.{forged}.{signature}",
        f"{part({'alg': 'none', 'typ': 'JWT'})}.{forged}.",
        f"{part({'alg': 'none', 'typ': 'JWT'})}.{body}.{signature}",
        "x.y.z",
    ):
        assert client.get(f"{V1}/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_sql_in_a_search_is_only_text(client, world) -> None:  # noqa: F811
    a, ids = world
    for query in ("'; DROP TABLE users; --", "x' OR '1'='1", "%_\\", "🙂" * 50, "a & | ! ( ) :*"):
        for params in ({"search": query}, {"q": query}):
            assert client.get(f"{V1}/learners", params=params, headers=a["trainer"]).status_code == 200
    assert client.get(f"{V1}/workspace", headers=a["trainer"]).status_code == 200


def test_answers_carry_protective_headers(client) -> None:  # noqa: F811
    headers = client.get(f"{V1}/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
