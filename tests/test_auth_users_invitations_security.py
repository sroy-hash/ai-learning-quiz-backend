import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx
import jwt
from pydantic import ValidationError

from app.core.auth import CurrentUser, get_current_user
from app.core.config import settings
from app.core.rate_limit import reset_rate_limiter
from app.core.security import hash_password, hash_token, verify_password
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.auth_tokens import Invitation, RefreshToken
from app.models.organization import Organization
from app.models.reference import User
from app.schemas.organization import OrganizationCreate, OrganizationUpdate
from app.services import auth_service, email_service, invitation_service, user_service
from app.services.chunking_service import build_chunks_with_metadata, chunk_text
from app.services.document_processor import (
    MD_MIME_TYPE,
    PDF_MIME_TYPE,
    TXT_MIME_TYPE,
    extract_text_with_metadata,
)
from app.services.email_service import EmailDeliveryResult


class TestDomainUnitAndValidation(unittest.TestCase):
    def test_argon2_password_hashing_and_verification(self):
        hashed = hash_password("SecureTest!123")
        self.assertTrue(hashed.startswith("$argon2"))
        self.assertTrue(verify_password("SecureTest!123", hashed))
        self.assertFalse(verify_password("WrongPassword", hashed))
        self.assertFalse(verify_password("", hashed))

    def test_organization_slug_and_plan_validation(self):
        ok = OrganizationCreate(name="Nisum Tech", slug="nisum-tech", plan="pro")
        self.assertEqual(ok.slug, "nisum-tech")
        for bad_slug in ("UpperCase", "has space", "bad_slug!", "double--dash"):
            with self.assertRaises(ValidationError):
                OrganizationCreate(name="Bad", slug=bad_slug, plan="free")
        with self.assertRaises(ValidationError):
            OrganizationCreate(name="Bad", slug="valid-slug", plan="enterprise")
        upd = OrganizationUpdate(name="New Name")
        self.assertEqual(upd.name, "New Name")

    def test_document_extraction_txt_and_md_and_errors(self):
        txt, pages = extract_text_with_metadata(b"Hello AI learning platform.\nSecond line.", TXT_MIME_TYPE)
        self.assertIn("Hello AI learning", txt)
        self.assertIsNone(pages)

        md_txt, md_pages = extract_text_with_metadata(b"# Heading\n\nSome markdown content.", MD_MIME_TYPE)
        self.assertIn("Heading", md_txt)
        self.assertIsNone(md_pages)

        with self.assertRaises(ValueError):
            extract_text_with_metadata(b"", TXT_MIME_TYPE)
        with self.assertRaises(ValueError):
            extract_text_with_metadata(b"data", "application/x-unknown")
        with self.assertRaises(ValueError):
            extract_text_with_metadata(b"not a real pdf", PDF_MIME_TYPE)

    def test_text_chunking_service(self):
        sample = "Paragraph word " * 300
        chunks = chunk_text(sample, chunk_size=200, overlap=40)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c) > 0 for c in chunks))
        meta = build_chunks_with_metadata(sample, chunk_size=200, overlap=40)
        self.assertEqual(len(meta), len(chunks))
        self.assertEqual(meta[0]["chunk_index"], 0)
        self.assertGreaterEqual(meta[0]["token_count"], 1)
        self.assertEqual(chunk_text("   "), [])
        with self.assertRaises(ValueError):
            chunk_text("abc", chunk_size=100, overlap=100)


class TestAuthUsersInvitationsSecurity(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.org_nisum = Organization(
            id=uuid.uuid4(), name="Nisum", slug="nisum", plan="free", created_at=datetime.now(timezone.utc)
        )
        self.org_other = Organization(
            id=uuid.uuid4(), name="Other Corp", slug="other-corp", plan="pro", created_at=datetime.now(timezone.utc)
        )
        now = datetime.now(timezone.utc)
        pw = hash_password("StrongPass!1")
        self.sa = User(id=uuid.uuid4(), email="sa@nisum.test", password_hash=pw, full_name="SA",
                       role="super_admin", organisation=self.org_nisum.id, is_active=True, created_at=now, updated_at=now)
        self.ad = User(id=uuid.uuid4(), email="ad@nisum.test", password_hash=pw, full_name="Admin",
                       role="admin", organisation=self.org_nisum.id, is_active=True, created_at=now, updated_at=now)
        self.ad_other = User(id=uuid.uuid4(), email="ad@other.test", password_hash=pw, full_name="Other Admin",
                             role="admin", organisation=self.org_other.id, is_active=True, created_at=now, updated_at=now)
        self.lr = User(id=uuid.uuid4(), email="lr@nisum.test", password_hash=pw, full_name="Learner",
                       role="learner", organisation=self.org_nisum.id, is_active=True, created_at=now, updated_at=now)
        self.lr_other = User(id=uuid.uuid4(), email="lr@other.test", password_hash=pw, full_name="Other Learner",
                             role="learner", organisation=self.org_other.id, is_active=True, created_at=now, updated_at=now)

        self.orgs = [self.org_nisum, self.org_other]
        self.users = [self.sa, self.ad, self.ad_other, self.lr, self.lr_other]
        self.rts: list[RefreshToken] = []
        self.invs: list[Invitation] = []
        self.sent_tokens: list[str] = []

        async def get_org_name(db, name):
            n = name.strip().lower()
            m = [o for o in self.orgs if o.name.strip().lower() == n]
            return m[0] if m else None

        async def get_org_id(db, oid):
            return next((o for o in self.orgs if o.id == oid), None)

        async def get_u_email(db, e):
            return next((u for u in self.users if u.email == e.strip().lower()), None)

        async def get_u_id(db, uid):
            return next((u for u in self.users if u.id == uid), None)

        async def create_u(db, full_name, email, password_hash, organisation, role="learner", commit=True):
            n = datetime.now(timezone.utc)
            u = User(id=uuid.uuid4(), full_name=full_name, email=email.lower(), password_hash=password_hash,
                     organisation=organisation, role=role, is_active=True, created_at=n, updated_at=n)
            self.users.append(u)
            return u

        async def upd_login(db, u):
            u.last_login_at = datetime.now(timezone.utc)
            return u

        async def cnt_admins(_db):
            return sum(1 for u in self.users if u.is_active and u.role in ("super_admin", "admin"))

        async def cnt_sa(_db):
            return sum(1 for u in self.users if u.is_active and u.role == "super_admin")

        async def set_role(db, u, role):
            u.role = role
            return u

        async def deact_u(db, u, commit=True):
            u.is_active = False
            return u

        async def list_u(db, page, page_size, organisation_id=None, role=None, is_active=None, search=None):
            omap = {o.id: o.name for o in self.orgs}
            rows = [u for u in self.users
                    if (organisation_id is None or u.organisation == organisation_id)
                    and (role is None or u.role == role)
                    and (is_active is None or u.is_active is is_active)
                    and (not search or search.lower() in u.email.lower() or search.lower() in u.full_name.lower())]
            start = (page - 1) * page_size
            return [(u, omap.get(u.organisation)) for u in rows[start:start + page_size]], len(rows)

        async def create_rt(db, user_id, family_id, token_hash, expires_at, user_agent=None, ip_address=None, commit=True):
            rt = RefreshToken(id=uuid.uuid4(), user_id=user_id, family_id=family_id, token_hash=token_hash,
                              expires_at=expires_at, revoked_at=None, replaced_by=None, created_at=datetime.now(timezone.utc))
            self.rts.append(rt)
            return rt

        async def get_rt(db, th, for_update=False):
            return next((r for r in self.rts if r.token_hash == th), None)

        async def rev_rt(db, token, revoked_at, replaced_by=None, commit=True):
            token.revoked_at = revoked_at
            if replaced_by is not None:
                token.replaced_by = replaced_by
            return token

        async def rev_fam(db, fid, revoked_at, commit=True):
            for r in self.rts:
                if r.family_id == fid and r.revoked_at is None:
                    r.revoked_at = revoked_at

        async def rev_all(db, uid, revoked_at, commit=True):
            for r in self.rts:
                if r.user_id == uid and r.revoked_at is None:
                    r.revoked_at = revoked_at

        async def create_inv(db, email, role, token_hash, invited_by, expires_at, commit=True):
            inv = Invitation(id=uuid.uuid4(), email=email.lower(), role=role, token_hash=token_hash,
                             invited_by=invited_by, expires_at=expires_at, created_at=datetime.now(timezone.utc))
            self.invs.append(inv)
            return inv

        async def get_inv_id(db, iid):
            return next((i for i in self.invs if i.id == iid), None)

        async def get_inv_hash(db, th, for_update=False):
            return next((i for i in self.invs if i.token_hash == th), None)

        async def get_open_inv(db, email):
            e = email.strip().lower()
            return next((i for i in self.invs if i.email == e and i.accepted_at is None and i.revoked_at is None), None)

        async def list_inv(db, page, page_size, organisation_id=None, status_filter=None, search=None):
            uorg = {u.id: u.organisation for u in self.users}
            rows = [i for i in self.invs
                    if (organisation_id is None or (i.invited_by and uorg.get(i.invited_by) == organisation_id))]
            start = (page - 1) * page_size
            return rows[start:start + page_size], len(rows)

        async def rev_inv(db, invitation, revoked_at, commit=True):
            invitation.revoked_at = revoked_at
            return invitation

        async def acc_inv(db, invitation, accepted_user_id, accepted_at, commit=True):
            invitation.accepted_at = accepted_at
            invitation.accepted_user_id = accepted_user_id
            return invitation

        async def send_email(recipient_email, role, raw_token, organisation_name):
            self.sent_tokens.append(raw_token)
            return EmailDeliveryResult(sent=True, mode="smtp", message="ok")

        class _FakeDB:
            async def commit(self): pass
            async def rollback(self): pass

        async def _fake_get_db():
            yield _FakeDB()

        self._patches = [
            patch.object(auth_service, "get_organization_by_name", get_org_name),
            patch.object(auth_service, "get_organization_by_id", get_org_id),
            patch.object(auth_service, "get_user_by_email", get_u_email),
            patch.object(auth_service, "get_user_by_id", get_u_id),
            patch.object(auth_service, "create_user", create_u),
            patch.object(auth_service, "update_last_login", upd_login),
            patch.object(auth_service, "count_active_admins", cnt_admins),
            patch.object(auth_service, "count_active_super_admins", cnt_sa),
            patch.object(auth_service, "set_user_role", set_role),
            patch.object(auth_service, "create_refresh_token", create_rt),
            patch.object(auth_service, "get_refresh_token_by_hash", get_rt),
            patch.object(auth_service, "revoke_refresh_token", rev_rt),
            patch.object(auth_service, "revoke_token_family", rev_fam),
            patch.object(user_service, "get_user_by_id", get_u_id),
            patch.object(user_service, "list_users_paginated", list_u),
            patch.object(user_service, "count_active_admins", cnt_admins),
            patch.object(user_service, "count_active_super_admins", cnt_sa),
            patch.object(user_service, "deactivate_user_record", deact_u),
            patch.object(user_service, "revoke_all_user_refresh_tokens", rev_all),
            patch.object(invitation_service, "get_user_by_email", get_u_email),
            patch.object(invitation_service, "get_user_by_id", get_u_id),
            patch.object(invitation_service, "create_user", create_u),
            patch.object(invitation_service, "get_organization_by_id", get_org_id),
            patch.object(invitation_service, "create_invitation_record", create_inv),
            patch.object(invitation_service, "get_invitation_by_id", get_inv_id),
            patch.object(invitation_service, "get_invitation_by_token_hash", get_inv_hash),
            patch.object(invitation_service, "get_open_invitation_by_email", get_open_inv),
            patch.object(invitation_service, "list_invitations_paginated", list_inv),
            patch.object(invitation_service, "revoke_invitation_record", rev_inv),
            patch.object(invitation_service, "mark_invitation_accepted", acc_inv),
            patch.object(invitation_service, "send_invitation_email", send_email),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)
        self._old_rl = settings.RATE_LIMIT_ENABLED
        app.dependency_overrides[get_db] = _fake_get_db
        settings.RATE_LIMIT_ENABLED = False
        reset_rate_limiter()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._patches:
            p.stop()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_ov)
        settings.RATE_LIMIT_ENABLED = self._old_rl
        reset_rate_limiter()

    def _as_user(self, u: User):
        async def _cu():
            return CurrentUser(id=u.id, email=u.email, full_name=u.full_name, role=u.role,
                               organisation=u.organisation, is_active=u.is_active)
        app.dependency_overrides[get_current_user] = _cu

    async def test_signup_rotation_reuse_detection_and_logout(self):
        r = await self.client.post("/api/v1/auth/signup", json={
            "full_name": "New Learner", "email": "new@nisum.test", "password": "Password@99",
            "role": "super_admin", "organisation": str(self.org_other.id),
        })
        self.assertEqual(r.status_code, 201)
        b = r.json()
        self.assertEqual(b["user"]["role"], "learner")
        self.assertEqual(b["user"]["organisation"], str(self.org_nisum.id))
        rt1 = b["refresh_token"]
        self.assertEqual(self.rts[-1].token_hash, hash_token(rt1))

        # Rotate
        r2 = await self.client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
        self.assertEqual(r2.status_code, 200)
        rt2 = r2.json()["refresh_token"]
        self.assertNotEqual(rt1, rt2)

        # Reuse rt1 -> revokes entire family
        r3 = await self.client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
        self.assertEqual(r3.status_code, 401)
        r4 = await self.client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
        self.assertEqual(r4.status_code, 401)

        # Login & logout
        lg = await self.client.post("/api/v1/auth/login", json={"email": "new@nisum.test", "password": "Password@99"})
        self.assertEqual(lg.status_code, 200)
        new_rt = lg.json()["refresh_token"]
        new_user = next(u for u in self.users if u.email == "new@nisum.test")
        self._as_user(self.ad_other)
        await self.client.post("/api/v1/auth/logout", json={"refresh_token": new_rt})
        # Foreign logout must NOT revoke owner's token
        self.assertIsNone(next(x for x in self.rts if x.token_hash == hash_token(new_rt)).revoked_at)

        self._as_user(new_user)
        lo = await self.client.post("/api/v1/auth/logout", json={"refresh_token": new_rt})
        self.assertEqual(lo.status_code, 204)
        self.assertEqual((await self.client.post("/api/v1/auth/refresh", json={"refresh_token": new_rt})).status_code, 401)

    async def test_role_management_and_org_isolation(self):
        self._as_user(self.ad)
        self.assertEqual((await self.client.patch(f"/api/v1/users/{self.ad.id}/role", json={"role": "super_admin"})).status_code, 403)
        self.assertEqual((await self.client.patch(f"/api/v1/users/{self.lr.id}/role", json={"role": "admin"})).status_code, 403)
        self.assertEqual((await self.client.patch(f"/api/v1/users/{self.sa.id}/role", json={"role": "learner"})).status_code, 403)
        self.assertEqual((await self.client.patch(f"/api/v1/users/{self.lr_other.id}/role", json={"role": "trainer"})).status_code, 404)
        self.assertEqual((await self.client.patch(f"/api/v1/users/{self.lr.id}/role", json={"role": "trainer", "org": "x"})).status_code, 422)
        self.assertEqual((await self.client.get(f"/api/v1/users?organisation={self.org_other.id}")).status_code, 403)
        self.assertEqual((await self.client.delete(f"/api/v1/users/{self.sa.id}")).status_code, 403)
        self._as_user(self.sa)
        self.assertEqual((await self.client.delete(f"/api/v1/users/{self.sa.id}")).status_code, 409)

    async def test_invitation_lifecycle_and_email_honesty(self):
        self._as_user(self.ad)
        r = await self.client.post("/api/v1/invitations", json={"email": "inv1@nisum.test", "role": "trainer"})
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("token", r.json())
        self.assertNotIn("token_hash", r.json())
        raw_tok = self.sent_tokens[-1]

        # Duplicate active invite -> 409
        self.assertEqual((await self.client.post("/api/v1/invitations", json={"email": "inv1@nisum.test", "role": "learner"})).status_code, 409)

        # Cross-org admin cannot revoke
        self._as_user(self.ad_other)
        self.assertEqual((await self.client.delete(f"/api/v1/invitations/{r.json()['id']}")).status_code, 404)

        # Accept validly (client tries to spoof role & org)
        acc = await self.client.post("/api/v1/auth/accept-invite", json={
            "token": raw_tok, "full_name": "Inv User", "password": "Password@99",
            "role": "super_admin", "organisation": str(self.org_other.id),
        })
        self.assertEqual(acc.status_code, 201)
        self.assertEqual(acc.json()["user"]["role"], "trainer")
        self.assertEqual(acc.json()["user"]["organisation"], str(self.org_nisum.id))

        # Replay fails -> 409
        self.assertEqual((await self.client.post("/api/v1/auth/accept-invite", json={
            "token": raw_tok, "full_name": "Replay", "password": "Password@99",
        })).status_code, 409)

        # Dev fallback email honesty
        with patch.object(settings, "SMTP_HOST", ""), patch.object(settings, "SMTP_FROM_EMAIL", ""), patch.object(settings, "ENVIRONMENT", "dev"):
            res = await email_service.send_invitation_email("x@test.io", "learner", "tok_secret", "Nisum")
            self.assertFalse(res.sent)
            self.assertEqual(res.mode, "dev_log")

    async def test_rate_limiting_returns_429_and_retry_after(self):
        settings.RATE_LIMIT_ENABLED = True
        old_lim = settings.RATE_LIMIT_AUTH_PER_MINUTE
        settings.RATE_LIMIT_AUTH_PER_MINUTE = 2
        reset_rate_limiter()
        try:
            r1 = await self.client.post("/api/v1/auth/login", json={"email": "no@x.test", "password": "bad"})
            r2 = await self.client.post("/api/v1/auth/login", json={"email": "no@x.test", "password": "bad"})
            r3 = await self.client.post("/api/v1/auth/login", json={"email": "no@x.test", "password": "bad"})
            self.assertEqual([r1.status_code, r2.status_code, r3.status_code], [401, 401, 429])
            self.assertIsNotNone(r3.headers.get("retry-after"))
            self.assertEqual(r3.json()["error"]["code"], "rate_limited")
        finally:
            settings.RATE_LIMIT_AUTH_PER_MINUTE = old_lim
            settings.RATE_LIMIT_ENABLED = False
            reset_rate_limiter()

    async def test_jwt_refresh_type_rejected_on_protected_route(self):
        bad_jwt = jwt.encode(
            {"sub": str(self.lr.id), "user_id": str(self.lr.id), "type": "refresh",
             "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
            settings.JWT_SECRET_KEY or "fallback-secret",
            algorithm=settings.JWT_ALGORITHM,
        )
        r = await self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_jwt}"})
        self.assertEqual(r.status_code, 401)


if __name__ == "__main__":
    unittest.main()
