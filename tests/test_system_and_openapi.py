import unittest

import httpx

from app.main import app as asgi_app
from app.main import fastapi_app as app


EXPECTED_PUBLIC_ROUTES = {
    ("GET", "/"),
    ("GET", "/health"),
    ("POST", "/api/v1/auth/signup"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/accept-invite"),
}


class TestSystemAndOpenAPI(unittest.IsolatedAsyncioTestCase):
    async def test_root_and_security_headers(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("running", r.json().get("message", "").lower())
        self.assertEqual(r.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(r.headers.get("x-frame-options"), "DENY")
        self.assertEqual(r.headers.get("referrer-policy"), "strict-origin-when-cross-origin")

    async def test_cors_allowed_and_disallowed_origins(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi_app), base_url="http://test") as client:
            for origin in ("http://localhost:5173", "http://localhost:3000"):
                r = await client.options(
                    "/api/v1/auth/login",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "Authorization,Content-Type",
                    },
                )
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers.get("access-control-allow-origin"), origin)

            blocked = await client.options(
                "/api/v1/auth/login",
                headers={
                    "Origin": "https://evil.example.com",
                    "Access-Control-Request-Method": "POST",
                },
            )
            self.assertNotEqual(blocked.headers.get("access-control-allow-origin"), "https://evil.example.com")

    async def test_openapi_security_and_route_counts(self):
        schema = app.openapi()
        self.assertIn("BearerAuth", schema["components"]["securitySchemes"])

        public_found = set()
        protected_count = 0
        for path, methods in schema["paths"].items():
            for method, op in methods.items():
                if method in ("get", "post", "put", "patch", "delete"):
                    pair = (method.upper(), path)
                    if op.get("security"):
                        protected_count += 1
                    else:
                        public_found.add(pair)

        self.assertEqual(public_found, EXPECTED_PUBLIC_ROUTES)
        self.assertEqual(protected_count, 78)
        self.assertEqual(protected_count + len(public_found), 84)

    async def test_unknown_route_uses_standard_error_shape(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/api/v1/does-not-exist")
        self.assertEqual(r.status_code, 404)
        body = r.json()
        self.assertIn("error", body)
        self.assertIn("code", body["error"])
        self.assertIn("message", body["error"])
        self.assertIn("details", body["error"])


if __name__ == "__main__":
    unittest.main()
