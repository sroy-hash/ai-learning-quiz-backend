"""Frontend compatibility tests: configurable CORS origins and unified OpenAPI contract."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_cors_origins_precedence_and_defaults() -> None:
    # 1. Explicit CORS_ORIGINS takes precedence over legacy CORS_ORIGIN.
    explicit = Settings(
        jwt_secret="x" * 32,
        cors_origins="https://app.example.com, https://admin.example.com/, https://app.example.com",
        cors_origin="http://legacy.example.com",
    )
    assert explicit.parsed_cors_origins() == [
        "https://app.example.com",
        "https://admin.example.com",
    ]

    # 2. If CORS_ORIGINS is unset, honor legacy CORS_ORIGIN.
    legacy = Settings(
        jwt_secret="x" * 32,
        cors_origins=None,
        cors_origin="http://legacy.example.com/",
    )
    assert legacy.parsed_cors_origins() == ["http://legacy.example.com"]

    # 3. If neither is configured, allow localhost:5173 and localhost:3000.
    defaults = Settings(
        jwt_secret="x" * 32,
        cors_origins=None,
        cors_origin=None,
    )
    assert defaults.parsed_cors_origins() == [
        "http://localhost:5173",
        "http://localhost:3000",
    ]


@pytest.mark.parametrize(
    "bad_origins",
    [
        "*",
        "http://localhost:5173, *",
        "https://*",
        "http://*.example.com",
    ],
)
def test_cors_rejects_wildcard_origins_after_normalization(bad_origins: str) -> None:
    s = Settings(jwt_secret="x" * 32, cors_origins=bad_origins)
    with pytest.raises(ValueError, match="Wildcard CORS origin"):
        s.parsed_cors_origins()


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


def test_every_json_body_has_a_valid_example():
    import json

    from pydantic import BaseModel

    from app.core.openapi_examples import EXAMPLES
    from app.main import app

    used = {
        content["schema"].get("$ref", "").rsplit("/", 1)[-1]
        for path in app.openapi()["paths"].values()
        for operation in path.values()
        for kind, content in operation.get("requestBody", {}).get("content", {}).items()
        if kind == "application/json"
    } - {""}
    assert used <= set(EXAMPLES), "add an example to app/core/openapi_examples.py"

    def models(base):
        for model in base.__subclasses__():
            yield model
            yield from models(model)

    by_name = {m.__name__: m for m in models(BaseModel) if m.__module__.startswith(("app.schemas", "app.api"))}
    for name, example in EXAMPLES.items():
        by_name[name].model_validate_json(json.dumps(example))
