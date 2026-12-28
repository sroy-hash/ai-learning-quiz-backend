
"""Structured JSON logging with request IDs.

Log arguments and exception texts can hold personal data, so they are never written.
What is written: the fixed message template of our own code, and the file and line of an error.
"""

import json
import logging
import re
import traceback
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from typing import Any

_EVENT_NAME = re.compile(r"[A-Za-z_ ]{1,80}")
request_id_var: ContextVar[str] = ContextVar("request_id", default="system")


class RequestIdFilter(logging.Filter):
    """Attach the current request ID to each log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    """Format log records as structured JSON without argument values."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "system"),
        }

        # Only templates such as "job_failed id=%s": text without placeholders may already contain values.
        if isinstance(record.msg, str) and record.name.startswith("app.") and (
            record.args or _EVENT_NAME.fullmatch(record.msg)
        ):
            payload["event"] = record.msg

        if record.exc_info and record.exc_info[0]:
            payload["exception_type"] = record.exc_info[0].__name__
            frames = traceback.extract_tb(record.exc_info[2])
            ours = [f for f in frames if "/app/" in f.filename and "site-packages" not in f.filename] or frames
            if ours:
                payload["exception_at"] = f"{ours[-1].filename.rsplit('/app/', 1)[-1]}:{ours[-1].lineno}"

        return json.dumps(payload)


def set_request_id(request_id: str) -> Token[str]:
    """Set the request ID for the current asynchronous context."""
    return request_id_var.set(request_id)


def reset_request_id(token: Token[str]) -> None:
    """Restore the previous request ID."""
    request_id_var.reset(token)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure application-wide JSON logging."""

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(logger_name).propagate = True
