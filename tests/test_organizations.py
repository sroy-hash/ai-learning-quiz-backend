import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import httpx
from sqlalchemy.exc import IntegrityError

from app.core.auth import CurrentUser, get_current_user
from app.db.dependencies import get_db
from app.main import fastapi_app as app
from app.models.organization import Organization
from app.services import organization_service


class _OrgMemDB:
    def __init__(self, orgs, fk_locked_ids=None):
        self.orgs = orgs
        self.fk_locked_ids = fk_locked_ids or set()

    async def delete(self, obj):
        if obj.id in self.fk_locked_ids:
            raise IntegrityError("DELETE", {}, Exception("foreign key violation"))
        if obj in self.orgs:
            self.orgs.remove(obj)

    async def commit(self): pass
    async def rollback(self): pass
    async def refresh(self, _obj): pass


class TestOrganizationsHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        now = datetime.now(timezone.utc)
        self.nisum = Organization(id=uuid.uuid4(), name="Nisum", slug="nisum", plan="free", created_at=now)
        self.orgs: list[Organization] = [self.nisum]
        self.fk_locked = {self.nisum.id}
        self.db = _OrgMemDB(self.orgs, self.fk_locked)

        self.sa = CurrentUser(id=uuid.uuid4(), email="sa@t.io", full_name="SA", role="super_admin", organisation=self.nisum.id)
        self.admin = CurrentUser(id=uuid.uuid4(), email="ad@t.io", full_name="Admin", role="admin", organisation=self.nisum.id)

        async def create_rec(db, name, slug, plan):
            org = Organization(id=uuid.uuid4(), name=name, slug=slug, plan=plan, created_at=datetime.now(timezone.utc))
            self.orgs.append(org)
            return org

        async def list_pag(db, page, page_size):
            start = (page - 1) * page_size
            return self.orgs[start:start + page_size], len(self.orgs)

        async def get_by_id(db, oid):
            return next((o for o in self.orgs if o.id == oid), None)

        async def get_by_slug(db, slug):
            return next((o for o in self.orgs if o.slug == slug), None)

        self._patches = [
            patch.object(organization_service, "create_organization_record", create_rec),
            patch.object(organization_service, "list_organizations_paginated", list_pag),
            patch.object(organization_service, "get_organization_by_id", get_by_id),
            patch.object(organization_service, "get_organization_by_slug", get_by_slug),
        ]
        for p in self._patches:
            p.start()

        self._old_ov = dict(app.dependency_overrides)

        async def fake_db():
            yield self.db

        app.dependency_overrides[get_db] = fake_db
        self._set_user(self.sa)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._patches:
            p.stop()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_ov)

    def _set_user(self, u: CurrentUser):
        async def _cu():
            return u
        app.dependency_overrides[get_current_user] = _cu

    async def test_full_organization_crud_and_integrity(self):
        # Create (default plan = free)
        r = await self.client.post("/api/v1/organizations", json={"name": "ABC Tech", "slug": "abc-tech"})
        self.assertEqual(r.status_code, 201)
        oid = r.json()["id"]
        self.assertEqual(r.json()["plan"], "free")

        # Duplicate slug -> 409
        dup = await self.client.post("/api/v1/organizations", json={"name": "Dup", "slug": "abc-tech", "plan": "pro"})
        self.assertEqual(dup.status_code, 409)

        # Invalid slug / plan / blank name -> 422
        self.assertEqual((await self.client.post("/api/v1/organizations", json={"name": "X", "slug": "Bad Slug"})).status_code, 422)
        self.assertEqual((await self.client.post("/api/v1/organizations", json={"name": "X", "slug": "ok-slug", "plan": "gold"})).status_code, 422)
        self.assertEqual((await self.client.post("/api/v1/organizations", json={"name": "   ", "slug": "ok-slug"})).status_code, 422)

        # List paginated
        lst = await self.client.get("/api/v1/organizations?page=1&page_size=10")
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(lst.json()["total"], 2)

        # Get existing & missing
        self.assertEqual((await self.client.get(f"/api/v1/organizations/{oid}")).status_code, 200)
        self.assertEqual((await self.client.get(f"/api/v1/organizations/{uuid.uuid4()}")).status_code, 404)

        # Update valid & conflict slug
        upd = await self.client.patch(f"/api/v1/organizations/{oid}", json={"name": "ABC Technologies", "plan": "pro"})
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["name"], "ABC Technologies")
        self.assertEqual(upd.json()["plan"], "pro")
        self.assertEqual((await self.client.patch(f"/api/v1/organizations/{oid}", json={"slug": "nisum"})).status_code, 409)

        # Deleting org referenced by users raises 409 (ON DELETE RESTRICT)
        self.assertEqual((await self.client.delete(f"/api/v1/organizations/{self.nisum.id}")).status_code, 409)

        # Deleting unreferenced org succeeds (204); repeat returns 404
        self.assertEqual((await self.client.delete(f"/api/v1/organizations/{oid}")).status_code, 204)
        self.assertEqual((await self.client.delete(f"/api/v1/organizations/{oid}")).status_code, 404)

        # Admin receives 403 on all org endpoints
        self._set_user(self.admin)
        self.assertEqual((await self.client.get("/api/v1/organizations")).status_code, 403)
        self.assertEqual((await self.client.post("/api/v1/organizations", json={"name": "No", "slug": "no"})).status_code, 403)


if __name__ == "__main__":
    unittest.main()
