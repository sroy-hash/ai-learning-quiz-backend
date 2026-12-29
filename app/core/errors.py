# """One error shape for the whole API: {"error": {"code", "message", "details"}}."""

# from typing import Any

# from fastapi import FastAPI, Request
# from fastapi.exceptions import RequestValidationError
# from fastapi.responses import JSONResponse
# from starlette.exceptions import HTTPException as StarletteHTTPException


# class AppError(Exception):
#     status_code = 500
#     code = "internal_error"

#     def __init__(self, message: str, details: list[Any] | None = None) -> None:
#         super().__init__(message)
#         self.message = message
#         self.details = details or []


# class BadRequest(AppError):
#     status_code, code = 400, "bad_request"


# class Unauthorized(AppError):
#     status_code, code = 401, "unauthorized"


# class Forbidden(AppError):
#     status_code, code = 403, "forbidden"


# class NotFound(AppError):
#     """Also used when a record belongs to another organisation (same answer on purpose)."""

#     status_code, code = 404, "not_found"


# class Conflict(AppError):
#     status_code, code = 409, "conflict"


# class FileTooLarge(AppError):
#     status_code, code = 413, "file_too_large"


# class UnsupportedFileType(AppError):
#     status_code, code = 415, "unsupported_file_type"


# class ValidationFailed(AppError):
#     status_code, code = 422, "validation_error"


# class RateLimited(AppError):
#     status_code, code = 429, "rate_limited"


# class LLMUnavailable(AppError):
#     status_code, code = 502, "llm_unavailable"


# _STATUS_TO_CODE = {
#     400: "bad_request",
#     401: "unauthorized",
#     403: "forbidden",
#     404: "not_found",
#     409: "conflict",
#     413: "file_too_large",
#     415: "unsupported_file_type",
#     422: "validation_error",
#     429: "rate_limited",
#     502: "llm_unavailable",
# }


# def error_body(code: str, message: str, details: list[Any] | None = None) -> dict[str, Any]:
#     return {"error": {"code": code, "message": message, "details": details or []}}


# async def _app_error_handler(_: Request, exc: AppError) -> JSONResponse:
#     return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details))


# async def _validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
#     details = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
#     return JSONResponse(status_code=422, content=error_body("validation_error", "Request validation failed", details))


# async def _http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
#     code = _STATUS_TO_CODE.get(exc.status_code, "error")
#     return JSONResponse(status_code=exc.status_code, content=error_body(code, str(exc.detail)), headers=exc.headers)


# def register_exception_handlers(app: FastAPI) -> None:
#     app.add_exception_handler(AppError, _app_error_handler)  # type: ignore[arg-type]
#     app.add_exception_handler(RequestValidationError, _validation_handler)  # type: ignore[arg-type]
#     app.add_exception_handler(StarletteHTTPException, _http_exception_handler)  # type: ignore[arg-type]


"""One error shape for the whole API: {"error": {"code", "message", "details"}}."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.logging import reset_request_id, set_request_id

logger = logging.getLogger(__name__)
_TEXT_ERRORS = {"22021", "22P05"}  # a NUL character in a text or JSON column


class AppError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, details: list[Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or []


class BadRequest(AppError):
    status_code, code = 400, "bad_request"


class Unauthorized(AppError):
    status_code, code = 401, "unauthorized"


class Forbidden(AppError):
    status_code, code = 403, "forbidden"


class NotFound(AppError):
    """Also used when a record belongs to another organisation (same answer on purpose)."""

    status_code, code = 404, "not_found"


class Conflict(AppError):
    status_code, code = 409, "conflict"


class FileTooLarge(AppError):
    status_code, code = 413, "file_too_large"


class UnsupportedFileType(AppError):
    status_code, code = 415, "unsupported_file_type"


class ValidationFailed(AppError):
    status_code, code = 422, "validation_error"


class RateLimited(AppError):
    status_code, code = 429, "rate_limited"


class LLMUnavailable(AppError):
    status_code, code = 502, "llm_unavailable"


_STATUS_TO_CODE = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    413: "file_too_large",
    415: "unsupported_file_type",
    422: "validation_error",
    429: "rate_limited",
    502: "llm_unavailable",
}


def error_body(code: str, message: str, details: list[Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or []}}


async def _app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details))


async def _validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content=error_body("validation_error", "Request validation failed", details))


async def _http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = _STATUS_TO_CODE.get(exc.status_code, "error")
    return JSONResponse(status_code=exc.status_code, content=error_body(code, str(exc.detail)), headers=exc.headers)


async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last resort: the same error shape, no exception text in the response or the log (only its type).

    Starlette runs this outside the request-ID and CORS middleware, so the request ID (stored on the request by
    RequestIdMiddleware) and the CORS headers are applied here.
    """
    request_id = getattr(request.state, "request_id", None)
    token = set_request_id(request_id) if request_id else None
    try:
        logger.error("Unhandled application exception", exc_info=exc, extra={"event": "unhandled_exception"})
    finally:
        if token is not None:
            reset_request_id(token)
    headers: dict[str, str] = {}
    if request_id:
        headers["x-request-id"] = request_id
    origin = request.headers.get("origin")
    if origin and origin in settings.parsed_cors_origins():
        headers.update(
            {"access-control-allow-origin": origin, "access-control-allow-credentials": "true", "vary": "Origin"}
        )
    return JSONResponse(
        status_code=500,
        content=error_body("internal_error", "An unexpected error occurred"),
        headers=headers,
    )


async def _database_error_handler(request: Request, exc: DBAPIError) -> JSONResponse:
    """Bad input that only the database can spot is the caller's mistake (4xx), not a server crash."""
    sqlstate = getattr(exc.orig, "sqlstate", None) or ""
    if sqlstate in _TEXT_ERRORS:
        return JSONResponse(status_code=422, content=error_body("validation_error", "The text contains a character that cannot be saved"))
    if sqlstate.startswith("23"):
        return JSONResponse(status_code=409, content=error_body("conflict", "This conflicts with data that already exists"))
    return await _unhandled_exception_handler(request, exc)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(DBAPIError, _database_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _unhandled_exception_handler)