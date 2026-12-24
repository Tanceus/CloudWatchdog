"""HTTP probes against monitored services."""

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


def perform_check(url: str, expected_status: int, timeout: float | None = None) -> CheckOutcome:
    timeout = settings.check_timeout_seconds if timeout is None else timeout
    started = time.perf_counter()
    try:
        response = httpx.get(url, timeout=timeout, follow_redirects=True)
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError) as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000
        return CheckOutcome(
            status_code=None,
            response_time_ms=round(elapsed_ms, 2),
            is_up=False,
            error=str(exc)[:500],
        )

    elapsed_ms = (time.perf_counter() - started) * 1000
    is_up = response.status_code == expected_status
    error = None if is_up else f"expected status {expected_status}, got {response.status_code}"
    return CheckOutcome(
        status_code=response.status_code,
        response_time_ms=round(elapsed_ms, 2),
        is_up=is_up,
        error=error,
    )
