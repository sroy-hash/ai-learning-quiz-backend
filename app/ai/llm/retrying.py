"""How requests to a hosted AI service are repeated."""

from tenacity import RetryCallState, retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.ai.errors import is_temporary

_growing = wait_exponential(multiplier=1, min=1, max=10)


def _wait(state: RetryCallState) -> float:
    """As long as the service asks for (at most half a minute), or else 1, 2, 4 seconds."""
    exc = state.outcome.exception() if state.outcome else None
    headers = getattr(getattr(exc, "response", None), "headers", None) or {}
    try:
        asked = float(headers.get("retry-after", 0))
    except ValueError:
        asked = 0.0
    return min(max(asked, _growing(state)), 30.0)


# Three tries. Not for a wrong key, a wrong request or an account without credit: those fail the same way again.
retry_temporary = retry(reraise=True, stop=stop_after_attempt(3), wait=_wait, retry=retry_if_exception(is_temporary))
