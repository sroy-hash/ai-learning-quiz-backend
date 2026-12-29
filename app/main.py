# """FastAPI application factory. Run: uvicorn app.main:app --reload"""

# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware

# from app.api.router import api_router
# from app.core.config import settings
# from app.core.errors import register_exception_handlers


# def create_app() -> FastAPI:
#     app = FastAPI(title="AI Learning & Quiz Platform API", version="1.0.0")
#     app.add_middleware(
#         CORSMiddleware,
#         allow_origins=[settings.cors_origin],
#         allow_credentials=True,
#         allow_methods=["*"],
#         allow_headers=["*"],
#     )
#     register_exception_handlers(app)
#     app.include_router(api_router, prefix="/api/v1")
#     return app


# app = create_app()



# """FastAPI application factory. Run: uvicorn app.main:app --reload"""

# from uuid import uuid4

# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware

# from app.api.router import api_router
# from app.core.config import settings
# from app.core.errors import register_exception_handlers
# from app.core.logging import configure_logging, reset_request_id, set_request_id


# class RequestIdMiddleware:
#     """Attach a generated request ID to each HTTP request and response."""

#     def __init__(self, app):
#         self.app = app

#     async def __call__(self, scope, receive, send):
#         if scope["type"] != "http":
#             await self.app(scope, receive, send)
#             return

#         request_id = str(uuid4())
#         token = set_request_id(request_id)

#         async def send_with_request_id(message):
#             if message["type"] == "http.response.start":
#                 headers = list(message.get("headers", []))
#                 headers.append((b"x-request-id", request_id.encode("ascii")))
#                 message["headers"] = headers

#             await send(message)

#         try:
#             await self.app(scope, receive, send_with_request_id)
#         finally:
#             reset_request_id(token)


# def create_app() -> FastAPI:
#     configure_logging()

#     app = FastAPI(title="AI Learning & Quiz Platform API", version="1.0.0")

#     app.add_middleware(
#         CORSMiddleware,
#         allow_origins=[settings.cors_origin],
#         allow_credentials=True,
#         allow_methods=["*"],
#         allow_headers=["*"],
#     )
#     app.add_middleware(RequestIdMiddleware)

#     register_exception_handlers(app)
#     app.include_router(api_router, prefix="/api/v1")

#     return app

# app = create_app()



from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import (
    configure_logging,
    reset_request_id,
    set_request_id,
)
from app.core.openapi_examples import add_examples
from app.services.usage import close_usage_sink, install_usage_sink

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),  # a file is never run as something else
    (b"x-frame-options", b"DENY"),  # no other website can show this one inside itself
    (b"referrer-policy", b"no-referrer"),  # links with a reset or invitation code do not reach other sites
]


class RequestIdMiddleware:
    """Attach a unique request ID to every HTTP request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id  # for the last-resort error handler
        token = set_request_id(request_id)

        async def send_with_request_id(message):
            if message["type"] == "http.response.start":
                headers = [
                    (key, value)
                    for key, value in message.get("headers", [])
                    if key.lower() != b"x-request-id"
                ]

                headers.append(
                    (b"x-request-id", request_id.encode("ascii"))
                )
                present = {key.lower() for key, _ in headers}
                headers.extend(h for h in SECURITY_HEADERS if h[0] not in present)

                message["headers"] = headers

            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            reset_request_id(token)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown resources."""

    install_usage_sink()
    yield
    await close_usage_sink()


def create_app() -> FastAPI:
    """Application factory."""

    configure_logging()

    app = FastAPI(
    title="AI Learning & Quiz Platform API",
    description="Backend API for the AI-powered learning and quiz platform.",
    version="1.0.0",
    lifespan=lifespan,
)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.parsed_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(RequestIdMiddleware)

    register_exception_handlers(app)

    app.include_router(
        api_router,
        prefix="/api/v1",
    )
    add_examples(app)

    return app


app = create_app()
