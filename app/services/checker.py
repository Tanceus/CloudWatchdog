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


async def _fetch_status(url: str, timeout: float) -> int:
    # httpx timeouts apply to each read, so one deadline covers the whole request instead.
    async with asyncio.timeout(timeout):
        async with httpx.AsyncClient(timeout=None, follow_redirects=True) as client:
            # Only the status is needed. Streaming avoids downloading the body.
            async with client.stream("GET", url) as response:
                return response.status_code


def fetch_status(url: str, timeout: float) -> int:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_fetch_status(url, timeout))
    finally:
        # Unlike asyncio.run, close() does not wait for a DNS lookup that is still running.
        loop.close()


def perform_check(url: str, expected_status: int, timeout: float | None = None) -> CheckOutcome:
    timeout = settings.check_timeout_seconds if timeout is None else timeout
    status_code = None
    started = time.perf_counter()
    try:
        status_code = fetch_status(url, timeout)
    except TimeoutError:
        error = f"timed out after {timeout:g}s"
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError) as exc:
        error = (str(exc) or type(exc).__name__)[:500]
    else:
        error = None if status_code == expected_status else f"expected status {expected_status}, got {status_code}"
    elapsed_ms = (time.perf_counter() - started) * 1000

    return CheckOutcome(
        status_code=status_code,
        response_time_ms=round(elapsed_ms, 2),
        is_up=error is None,
        error=error,
    )
