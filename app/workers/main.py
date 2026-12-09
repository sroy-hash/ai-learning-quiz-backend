import logging
import signal
import time
from types import FrameType

from app.core.config import get_settings

logger = logging.getLogger("app.worker")
_running = True


def _handle_shutdown(signum: int, _frame: FrameType | None) -> None:
    """Handle graceful worker shutdown signals."""
    global _running
    logger.info("Received shutdown signal %s; stopping worker loop.", signum)
    _running = False


def main() -> None:
    """Basic background worker entry point."""
    settings = get_settings()
    logging.basicConfig(
        level=settings.LOG_LEVEL,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGTERM, _handle_shutdown)

    logger.info(
        "Worker started in %s environment (poll interval: %ss).",
        settings.ENVIRONMENT,
        settings.WORKER_POLL_INTERVAL_SECONDS,
    )

    while _running:
        # Placeholder loop until domain tasks are registered.
        time.sleep(settings.WORKER_POLL_INTERVAL_SECONDS)

    logger.info("Worker exited cleanly.")


if __name__ == "__main__":
    main()
