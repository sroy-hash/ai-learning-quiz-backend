"""Which AI errors pass by themselves, and what to tell a person about the others."""

import httpx

_USED_UP = ("insufficient_quota", "billing", "spending", "credit balance", "exceeded your current quota")


class JobRefused(ValueError):
    """The work cannot succeed with this input, so trying again is pointless. The message is shown to the user."""


def status_of(exc: BaseException) -> int | None:
    status = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    return status if isinstance(status, int) else None


def quota_used_up(exc: BaseException) -> bool:
    """The account has no credit left. Unlike too many requests in one minute, waiting does not help."""
    if status_of(exc) not in (400, 402, 403, 429):
        return False
    response = getattr(exc, "response", None)
    try:
        body = response.text if response is not None else ""
    except httpx.ResponseNotRead:
        body = ""
    text = f"{exc} {getattr(exc, 'code', '')} {body}".lower()
    return any(sign in text for sign in _USED_UP)


def _unreachable(exc: BaseException) -> bool:
    # The SDKs' own connection and timeout errors, by name: a server without that SDK still loads this file.
    names = {cls.__name__ for cls in type(exc).__mro__}
    return isinstance(exc, (httpx.TransportError, ConnectionError, TimeoutError)) or "APIConnectionError" in names


def is_temporary(exc: BaseException) -> bool:
    """Too many requests, a busy or restarting AI server, or a dropped connection."""
    if quota_used_up(exc):
        return False
    status = status_of(exc)
    return status in (408, 409, 429) or (status or 0) >= 500 or (status is None and _unreachable(exc))


def explain(exc: BaseException) -> str | None:
    """A sentence for the user, or None when only the log can help."""
    if isinstance(exc, JobRefused):
        return str(exc)
    if quota_used_up(exc):
        return "The AI account has no credit left. Please tell your administrator."
    status = status_of(exc)
    if status in (401, 403):
        return "The AI service refused the server's key. Please tell your administrator."
    if status == 404:
        return "The AI model of this server was not found. Please tell your administrator."
    if status == 429:
        return "The AI service is busy. Please try again in a few minutes."
    if _unreachable(exc) or (status or 0) >= 500:
        return "The AI service could not be reached. Please try again in a few minutes."
    return None
