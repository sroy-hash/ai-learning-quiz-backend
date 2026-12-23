"""Frontend compatibility tests: configurable CORS origins and unified OpenAPI contract."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_parsed_cors_origins_supports_comma_separated_and_blocks_wildcard() -> None:
    s = Settings(
        jwt_secret="x" * 32,
        cors_origins="http://localhost:5173, http://localhost:3000/, *, http://localhost:5173",
    )
    assert s.parsed_cors_origins() == ["http://localhost:5173", "http://localhost:3000"]


def test_cors_preflight_allows_configured_dev_origins_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config as config_mod

    monkeypatch.setattr(
        config_mod.settings,
        "cors_origins",
        "http://localhost:5173,http://localhost:3000",
    )
    app = create_app()
    with TestClient(app) as client:
        for origin in ("http://localhost:5173", "http://localhost:3000"):
            resp = client.options(
                "/api/v1/health",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                },
            )
            assert resp.status_code == 200
            assert resp.headers.get("access-control-allow-origin") == origin
            assert resp.headers.get("access-control-allow-credentials") == "true"

        denied = client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert denied.headers.get("access-control-allow-origin") is None


def test_openapi_spec_excludes_organizations_and_exposes_evaluation_detail() -> None:
    app = create_app()
    schema = app.openapi()
    paths = schema["paths"]
    assert not any(p.startswith("/api/v1/organizations") for p in paths)
    assert "/api/v1/evaluations/{run_id}" in paths
    assert "get" in paths["/api/v1/evaluations/{run_id}"]
    assert "/api/v1/courses/{course_id}/documents" in paths
    assert "/api/v1/tutor/conversations/{conversation_id}/messages" in paths
