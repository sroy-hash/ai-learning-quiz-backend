from fastapi import HTTPException, status


class AppError(Exception):
    """Consistent application error mapped to the project's JSON error shape."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict | str] | None = None,
    ):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details if details is not None else []
        super().__init__(message)


def raise_error(
    status_code: int,
    code: str,
    message: str,
    details: list[dict | str] | None = None,
) -> None:
    """Raise a FastAPI HTTPException using the shared error shape."""
    raise HTTPException(
        status_code=status_code,
        detail={
            "error": {
                "code": code,
                "message": message,
                "details": details if details is not None else [],
            }
        },
    )


def build_error_payload(
    code: str,
    message: str,
    details: list[dict | str] | None = None,
) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details if details is not None else [],
        }
    }


def bad_request(message: str, details: list[dict | str] | None = None) -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, "bad_request", message, details)


def unauthorized(message: str = "Authentication required.") -> AppError:
    return AppError(status.HTTP_401_UNAUTHORIZED, "unauthorized", message)


def forbidden(message: str = "You do not have permission to perform this action.") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, "forbidden", message)


def not_found(message: str = "Resource not found.") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "not_found", message)


def conflict(message: str) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, "conflict", message)


def unprocessable(message: str, details: list[dict | str] | None = None) -> AppError:
    return AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "validation_error", message, details)


def llm_unavailable(message: str = "The language model call failed after retries.") -> AppError:
    return AppError(status.HTTP_502_BAD_GATEWAY, "llm_unavailable", message)
