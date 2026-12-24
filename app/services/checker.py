"""HTTP probes against monitored services."""

import asyncio
import time
from dataclasses import dataclass

import httpx

from app.config import settings


@dataclass(frozen=True)
class CheckOutcome:
    status_code: int | None
    response_time_ms: float
    is_up: bool
    error: str | None


# Loading CA certificates is slow, so it happens once instead of on every check.
_SSL_CONTEXT = httpx.create_ssl_context()


class Stopwatch:
    """Times the request alone. Setup before start() is not the monitored service's latency."""

    def __init__(self) -> None:
        self.start()

    def start(self) -> None:
        self._started = time.perf_counter()

    def elapsed_ms(self) -> float:
        return round((time.perf_counter() - self._started) * 1000, 2)


async def _fetch_status(url: str, timeout: float, stopwatch: Stopwatch) -> int:
    async with httpx.AsyncClient(verify=_SSL_CONTEXT, timeout=None, follow_redirects=True) as client:
        stopwatch.start()
        # httpx timeouts apply to each read, so one deadline covers the whole request instead.
        async with asyncio.timeout(timeout):
            # Only the status is needed. Streaming avoids downloading the body.
            async with client.stream("GET", url) as response:
                return response.status_code


def fetch_status(url: str, timeout: float, stopwatch: Stopwatch) -> int:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_fetch_status(url, timeout, stopwatch))
    finally:
        # Unlike asyncio.run, close() does not wait for a DNS lookup that is still running.
        loop.close()


def perform_check(url: str, expected_status: int, timeout: float | None = None) -> CheckOutcome:
    timeout = settings.check_timeout_seconds if timeout is None else timeout
    status_code = None
    stopwatch = Stopwatch()
    try:
        status_code = fetch_status(url, timeout, stopwatch)
    except TimeoutError:
        error = f"timed out after {timeout:g}s"
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError) as exc:
        error = (str(exc) or type(exc).__name__)[:500]
    else:
        error = None if status_code == expected_status else f"expected status {expected_status}, got {status_code}"

    return CheckOutcome(
        status_code=status_code,
        response_time_ms=stopwatch.elapsed_ms(),
        is_up=error is None,
        error=error,
    )
