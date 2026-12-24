"""Threshold alerts. A log line is the notification for this version."""

import logging

from app.config import settings
from app.monitoring.system import SystemSnapshot
from app.services.metrics import ALERTS, remove_alert_metrics

logger = logging.getLogger("cloudwatchdog.alerts")

_active: dict[str, bool] = {}


def reset_alert_state() -> None:
    _active.clear()


def forget_service_alerts(service_name: str) -> None:
    for alert_type in (f"service_down:{service_name}", f"latency:{service_name}"):
        _active.pop(alert_type, None)
        remove_alert_metrics(alert_type)


def _signal(alert_type: str, message: str, active: bool) -> None:
    was_active = _active.get(alert_type, False)
    _active[alert_type] = active
    if active and not was_active:
        logger.warning("ALERT %s", message)
        ALERTS.labels(alert_type=alert_type).inc()


def evaluate_system_alerts(snapshot: SystemSnapshot) -> None:
    _signal(
        "cpu",
        f"CPU usage {snapshot.cpu_percent:.1f}% exceeds {settings.cpu_alert_threshold:.0f}%",
        snapshot.cpu_percent > settings.cpu_alert_threshold,
    )
    _signal(
        "memory",
        f"memory usage {snapshot.memory_percent:.1f}% exceeds {settings.memory_alert_threshold:.0f}%",
        snapshot.memory_percent > settings.memory_alert_threshold,
    )
    _signal(
        "disk",
        f"disk usage {snapshot.disk_percent:.1f}% exceeds {settings.disk_alert_threshold:.0f}%",
        snapshot.disk_percent > settings.disk_alert_threshold,
    )


def alert_service_check(
    service_name: str,
    *,
    is_up: bool,
    response_time_ms: float,
    latency_threshold_ms: float,
    error: str | None,
) -> None:
    detail = error or "service unavailable"
    _signal(
        f"service_down:{service_name}",
        f"service {service_name} unavailable ({detail})",
        not is_up,
    )
    _signal(
        f"latency:{service_name}",
        f"service {service_name} latency {response_time_ms:.1f}ms exceeds {latency_threshold_ms:.1f}ms",
        response_time_ms > latency_threshold_ms,
    )
