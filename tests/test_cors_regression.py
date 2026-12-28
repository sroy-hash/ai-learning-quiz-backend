import unittest

import httpx

from app.core.auth import get_current_user
from app.main import app, fastapi_app


class TestCORSRegression(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._old_ov = dict(fastapi_app.dependency_overrides)

    async def asyncTearDown(self):
        fastapi_app.dependency_overrides.clear()
        fastapi_app.dependency_overrides.update(self._old_ov)

    async def test_normal_response_cors_allowed_and_unauthorized_origins(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            for origin in ("http://localhost:5173", "http://localhost:3000"):
                r = await client.get("/", headers={"Origin": origin})
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers.get_list("access-control-allow-origin"), [origin])
                self.assertEqual(r.headers.get_list("access-control-allow-credentials"), ["true"])

            bad = await client.get("/", headers={"Origin": "https://evil.example.com"})
            self.assertEqual(bad.status_code, 200)
            self.assertEqual(bad.headers.get_list("access-control-allow-origin"), [])

    async def test_handled_http_exceptions_include_cors_headers_and_error_shape(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            r404 = await client.get("/api/v1/nonexistent", headers={"Origin": "http://localhost:5173"})
            self.assertEqual(r404.status_code, 404)
            self.assertEqual(r404.headers.get_list("access-control-allow-origin"), ["http://localhost:5173"])
            self.assertEqual(r404.headers.get_list("access-control-allow-credentials"), ["true"])
            self.assertIn("error", r404.json())

            r401 = await client.get("/api/v1/auth/me", headers={"Origin": "http://localhost:3000"})
            self.assertEqual(r401.status_code, 401)
            self.assertEqual(r401.headers.get_list("access-control-allow-origin"), ["http://localhost:3000"])
            self.assertEqual(r401.headers.get_list("access-control-allow-credentials"), ["true"])
            self.assertIn("error", r401.json())

    async def test_preflight_options_multiple_origins(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            for origin in ("http://localhost:5173", "http://localhost:3000"):
                r = await client.options(
                    "/api/v1/courses",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "Authorization,Content-Type",
                    },
                )
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers.get_list("access-control-allow-origin"), [origin])
                self.assertEqual(r.headers.get_list("access-control-allow-credentials"), ["true"])

            denied = await client.options(
                "/api/v1/courses",
                headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "POST"},
            )
            self.assertEqual(denied.headers.get_list("access-control-allow-origin"), [])

    async def test_unhandled_500_exception_includes_cors_headers_only_for_allowed_origins(self):
        async def _boom():
            raise RuntimeError("Simulated unhandled failure for CORS test")

        fastapi_app.dependency_overrides[get_current_user] = _boom
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            for origin in ("http://localhost:5173", "http://localhost:3000"):
                r_allowed = await client.get("/api/v1/auth/me", headers={"Origin": origin})
                self.assertEqual(r_allowed.status_code, 500)
                self.assertEqual(r_allowed.headers.get_list("access-control-allow-origin"), [origin])
                self.assertEqual(r_allowed.headers.get_list("access-control-allow-credentials"), ["true"])

            r_denied = await client.get("/api/v1/auth/me", headers={"Origin": "https://evil.example.com"})
            self.assertEqual(r_denied.status_code, 500)
            self.assertEqual(r_denied.headers.get_list("access-control-allow-origin"), [])

    async def test_openapi_and_swagger_docs_served_through_outer_cors_wrapper(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            oa = await client.get("/openapi.json", headers={"Origin": "http://localhost:5173"})
            self.assertEqual(oa.status_code, 200)
            self.assertEqual(oa.headers.get_list("access-control-allow-origin"), ["http://localhost:5173"])
            self.assertIn("/api/v1/auth/login", oa.json()["paths"])

            docs = await client.get("/docs", headers={"Origin": "http://localhost:5173"})
            self.assertEqual(docs.status_code, 200)


if __name__ == "__main__":
    unittest.main()
