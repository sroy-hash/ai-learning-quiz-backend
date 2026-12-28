from fastapi.testclient import TestClient

from app.core.dependencies import require_role
from app.main import app


def test_openapi_is_served_and_health_is_under_v1() -> None:
    client = TestClient(app)
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/health" in paths


def test_missing_token_uses_the_error_shape() -> None:
    from fastapi import Depends, FastAPI

    probe = FastAPI()
    from app.core.errors import register_exception_handlers

    register_exception_handlers(probe)

    @probe.get("/probe")
    async def probe_route(_: object = Depends(require_role("learner"))) -> dict[str, str]:
        return {"ok": "yes"}

    response = TestClient(probe).get("/probe")
    assert response.status_code == 401
    expected = {"error": {"code": "unauthorized", "message": "Missing bearer token", "details": []}}
    assert response.json() == expected
