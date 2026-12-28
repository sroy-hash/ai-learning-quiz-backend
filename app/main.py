from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.analytics import router as analytics_router
from app.api.assignments import router as assignments_router
from app.api.attempts import router as attempts_router
from app.api.auth import router as auth_router
from app.api.course_documents import router as course_documents_router
from app.api.courses import router as courses_router
from app.api.documents import router as documents_router
from app.api.evaluation import router as evaluation_router
from app.api.jobs import router as jobs_router
from app.api.organizations import router as organizations_router
from app.api.quizzes import router as quizzes_router
from app.api.tutor import router as tutor_router
from app.api.users import router as users_router
from app.core.config import settings
from app.core.errors import AppError, build_error_payload
from app.db.session import engine


fastapi_app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI Learning & Quiz Platform Backend API.\n\n"
        "**Authentication & RBAC:** Click **Authorize** above and paste a signed "
        "Bearer JWT access token (without the `Bearer ` prefix). All protected "
        "operations enforce centralized RBAC (`app/core/rbac.py`) using the existing "
        "roles: `super_admin`, `admin`, `trainer`, and `learner`. Public endpoints: "
        "`/`, `/health`, `/api/v1/auth/signup`, `/api/v1/auth/login`, "
        "`/api/v1/auth/refresh`, and `/api/v1/auth/accept-invite`."
    ),
)

cors_origins = [
    origin.strip()
    for origin in settings.CORS_ORIGINS.split(",")
    if origin.strip()
]


@fastapi_app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@fastapi_app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_request: Request, exc: StarletteHTTPException):
    headers = getattr(exc, "headers", None)
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail, headers=headers)
    return JSONResponse(
        status_code=exc.status_code,
        content=build_error_payload("http_error", str(exc.detail)),
        headers=headers,
    )


@fastapi_app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content=build_error_payload(exc.code, exc.message, exc.details),
    )


@fastapi_app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError):
    details = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []))
        details.append({"field": loc, "message": err.get("msg", "Invalid value")})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=build_error_payload(
            "validation_error",
            "Request validation failed.",
            details,
        ),
    )


@fastapi_app.exception_handler(IntegrityError)
async def integrity_error_handler(_request: Request, exc: IntegrityError):
    error_text = str(exc.orig) if exc.orig is not None else str(exc)
    if "unique" in error_text.lower() or "duplicate" in error_text.lower():
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=build_error_payload("conflict", "A conflicting record already exists."),
        )
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=build_error_payload("bad_request", "Database constraint violation."),
    )


# Register all API v1 routers
API_V1_PREFIX = "/api/v1"
fastapi_app.include_router(auth_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(users_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(organizations_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(courses_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(course_documents_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(documents_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(jobs_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(quizzes_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(attempts_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(assignments_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(tutor_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(analytics_router, prefix=API_V1_PREFIX)
fastapi_app.include_router(evaluation_router, prefix=API_V1_PREFIX)


@fastapi_app.get("/")
def root():
    return {
        "message": "AI Learning & Quiz Platform API is running"
    }


@fastapi_app.get("/health")
async def health():
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "database": "unreachable"},
        )


# Wrap the entire FastAPI application with CORSMiddleware so it sits outside
# ServerErrorMiddleware and attaches CORS headers even on unhandled 500 responses.
app = CORSMiddleware(
    app=fastapi_app,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
