"""Admin user management and invitations (single organisation). Ported from backend-krishna."""

import uuid

from app.core.security import create_access_token
from tests import b2_helpers
from tests.b2_helpers import _run, client, make_org  # noqa: F401


def _user(role: str) -> dict:
    uid = uuid.uuid4()
    _run([
        (
            "INSERT INTO users (id, email, password_hash, full_name, role) VALUES (:i, :e, 'x', 'Test', :r)",
            {"i": uid, "e": f"{uid.hex}@example.com", "r": role},
        )
    ])
    # The schema trigger forbids deleting the last active super_admin, so test super_admins
    # are left in the throwaway test DB instead of being removed during teardown.
    if role != "super_admin":
        b2_helpers._created_users.append(uid)
    return {"id": uid, "headers": {"Authorization": f"Bearer {create_access_token(uid, role)}"}}


def _email() -> str:
    return f"invitee-{uuid.uuid4().hex}@example.com"


def test_only_admin_roles_can_list_users(client) -> None:  # noqa: F811
    ctx = make_org()
    assert client.get("/api/v1/users", headers=ctx["learner"]).status_code == 403
    assert client.get("/api/v1/users", headers=ctx["trainer"]).status_code == 403
    admin = _user("admin")
    ok = client.get("/api/v1/users", headers=admin["headers"])
    assert ok.status_code == 200
    body = ok.json()
    assert {"items", "total", "page", "page_size"} <= body.keys()
    assert "password_hash" not in body["items"][0]


def test_admin_invites_trainer_and_list_hides_token(client) -> None:  # noqa: F811
    admin = _user("admin")
    email = _email()
    resp = client.post("/api/v1/invitations", json={"email": email, "role": "trainer"}, headers=admin["headers"])
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending" and body["role"] == "trainer" and body["email"] == email
    listed = client.get(f"/api/v1/invitations?q={email}", headers=admin["headers"])
    assert listed.json()["total"] == 1
    assert "token" not in listed.text


def test_duplicate_open_invitation_conflicts(client) -> None:  # noqa: F811
    admin = _user("admin")
    email = _email()
    payload = {"email": email, "role": "learner"}
    assert client.post("/api/v1/invitations", json=payload, headers=admin["headers"]).status_code == 201
    assert client.post("/api/v1/invitations", json=payload, headers=admin["headers"]).status_code == 409


def test_existing_user_cannot_be_invited(client) -> None:  # noqa: F811
    admin = _user("admin")
    learner = _user("learner")
    email = f"{learner['id'].hex}@example.com"
    _run([("UPDATE users SET email = :e WHERE id = :i", {"e": email, "i": learner["id"]})])
    resp = client.post("/api/v1/invitations", json={"email": email, "role": "learner"}, headers=admin["headers"])
    assert resp.status_code == 409


def test_admin_role_invites_are_super_admin_only(client) -> None:  # noqa: F811
    admin = _user("admin")
    super_admin = _user("super_admin")
    assert client.post(
        "/api/v1/invitations", json={"email": _email(), "role": "admin"}, headers=admin["headers"]
    ).status_code == 403
    assert client.post(
        "/api/v1/invitations", json={"email": _email(), "role": "admin"}, headers=super_admin["headers"]
    ).status_code == 201


def test_super_admin_role_cannot_be_invited(client) -> None:  # noqa: F811
    super_admin = _user("super_admin")
    resp = client.post(
        "/api/v1/invitations", json={"email": _email(), "role": "super_admin"}, headers=super_admin["headers"]
    )
    assert resp.status_code == 422


def test_revoke_and_filter_invitations(client) -> None:  # noqa: F811
    admin = _user("admin")
    created = client.post(
        "/api/v1/invitations", json={"email": _email(), "role": "trainer"}, headers=admin["headers"]
    ).json()
    assert client.delete(f"/api/v1/invitations/{created['id']}", headers=admin["headers"]).status_code == 204
    revoked = client.get("/api/v1/invitations?status=revoked", headers=admin["headers"]).json()
    assert created["id"] in {item["id"] for item in revoked["items"]}
    assert all(item["status"] == "revoked" for item in revoked["items"])


def test_deactivation_rules(client) -> None:  # noqa: F811
    admin = _user("admin")
    super_admin = _user("super_admin")
    trainer = _user("trainer")
    assert client.delete(f"/api/v1/users/{admin['id']}", headers=admin["headers"]).status_code == 409
    assert client.delete(f"/api/v1/users/{super_admin['id']}", headers=admin["headers"]).status_code == 403
    assert client.delete(f"/api/v1/users/{trainer['id']}", headers=admin["headers"]).status_code == 204
    listed = client.get("/api/v1/users?role=trainer&q=" + trainer["id"].hex, headers=admin["headers"]).json()
    assert [u["is_active"] for u in listed["items"]] == [False]


def test_deactivated_user_token_is_rejected_immediately(client) -> None:  # noqa: F811
    admin = _user("admin")
    trainer = _user("trainer")
    assert client.get("/api/v1/auth/me", headers=trainer["headers"]).status_code == 200
    assert client.delete(f"/api/v1/users/{trainer['id']}", headers=admin["headers"]).status_code == 204
    # The access token is still unexpired; only the DB check can reject it.
    assert client.get("/api/v1/auth/me", headers=trainer["headers"]).status_code == 401


def test_invitation_link_creates_account_once(client, monkeypatch) -> None:  # noqa: F811
    # Sessions store the caller's address in an INET column; the default "testclient" host is not an IP.
    monkeypatch.setattr(client._transport, "client", ("127.0.0.1", 50000))
    admin = _user("admin")
    created = client.post(
        "/api/v1/invitations", json={"email": _email(), "role": "learner"}, headers=admin["headers"]
    ).json()
    assert created["invite_path"] == f"/invite/{created['invite_token']}"
    body = {"token": created["invite_token"], "name": "New Learner", "password": "Accept-pass-123"}
    accepted = client.post("/api/v1/auth/accept-invite", json=body)
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["role"] == "learner"
    b2_helpers._created_users.append(uuid.UUID(accepted.json()["user"]["id"]))
    assert client.post("/api/v1/auth/accept-invite", json=body).status_code == 400


def test_role_change_rules_and_stale_token(client) -> None:  # noqa: F811
    admin, boss, trainer = _user("admin"), _user("super_admin"), _user("trainer")

    def change(actor: dict, target: dict, role: str) -> int:
        return client.patch(
            f"/api/v1/users/{target['id']}/role", json={"role": role}, headers=actor["headers"]
        ).status_code

    assert change(admin, trainer, "admin") == 403
    assert change(admin, boss, "learner") == 403
    assert change(admin, admin, "super_admin") == 409
    assert change(trainer, admin, "learner") == 403
    assert change(admin, trainer, "learner") == 200
    # The old token still claims "trainer" and must stop working at once.
    assert client.get("/api/v1/auth/me", headers=trainer["headers"]).status_code == 401
    assert change(boss, trainer, "admin") == 200


def test_an_invitation_can_be_sent_again(client) -> None:  # noqa: F811
    admin, boss = _user("admin")["headers"], _user("super_admin")["headers"]
    made = client.post("/api/v1/invitations", json={"email": _email(), "role": "learner"}, headers=admin).json()
    again = client.post(f"/api/v1/invitations/{made['id']}/resend", headers=admin)
    assert again.status_code == 200 and again.json()["invite_token"] != made["invite_token"]

    def accept(token: str) -> int:
        body = {"token": token, "name": "New Person", "password": "A-good-Password-1"}
        return client.post("/api/v1/auth/accept-invite", json=body).status_code

    assert accept(made["invite_token"]) in (400, 401, 404, 409, 410)  # the first link is dead
    assert accept(again.json()["invite_token"]) in (200, 201)  # the new one works
    assert client.post(f"/api/v1/invitations/{made['id']}/resend", headers=admin).status_code == 409  # already used
    gone = client.post("/api/v1/invitations", json={"email": _email(), "role": "learner"}, headers=admin).json()
    client.delete(f"/api/v1/invitations/{gone['id']}", headers=admin)
    assert client.post(f"/api/v1/invitations/{gone['id']}/resend", headers=admin).status_code == 409
    boss_invite = client.post("/api/v1/invitations", json={"email": _email(), "role": "admin"}, headers=boss).json()
    assert client.post(f"/api/v1/invitations/{boss_invite['id']}/resend", headers=admin).status_code == 403
