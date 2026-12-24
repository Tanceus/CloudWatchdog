"""Prometheus metrics for requests, health checks, and the host."""

from prometheus_client import Counter, Gauge, Histogram

REQUEST_COUNT = Counter(
    "watchdog_http_requests_total",
    "HTTP requests handled by CloudWatchdog",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "watchdog_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)
HEALTH_CHECKS = Counter(
    "watchdog_health_checks_total",
    "Health check results",
    ["service", "result"],
)
HEALTH_LATENCY = Histogram(
    "watchdog_health_check_duration_seconds",
    "Monitored service response time in seconds",
    ["service"],
)
FAILURES = Counter(
    "watchdog_failures_total",
    "Failed health checks",
    ["service"],
)
SERVICE_UP = Gauge(
    "watchdog_service_up",
    "1 when the latest health check matched the expected status",
    ["service"],
)
CPU_PERCENT = Gauge("watchdog_cpu_percent", "CPU usage percent of the API host")
MEMORY_PERCENT = Gauge("watchdog_memory_percent", "Memory usage percent of the API host")
DISK_PERCENT = Gauge("watchdog_disk_percent", "Disk usage percent of the API host")
PROCESS_COUNT = Gauge("watchdog_process_count", "Running process count on the API host")
ALERTS = Counter(
    "watchdog_alerts_total",
    "Threshold alerts that started firing",
    ["alert_type"],
)


def update_system_gauges(cpu_percent: float, memory_percent: float, disk_percent: float, process_count: int) -> None:
    CPU_PERCENT.set(cpu_percent)
    MEMORY_PERCENT.set(memory_percent)
    DISK_PERCENT.set(disk_percent)
    PROCESS_COUNT.set(process_count)


def _remove_series(metric: Counter | Gauge | Histogram, *labels: str) -> None:
    try:
        metric.remove(*labels)
    except KeyError:
        pass  # the series was never recorded


def remove_service_metrics(service_name: str) -> None:
    for metric in (SERVICE_UP, HEALTH_LATENCY, FAILURES):
        _remove_series(metric, service_name)
    for result in ("up", "down"):
        _remove_series(HEALTH_CHECKS, service_name, result)


def remove_alert_metrics(alert_type: str) -> None:
    _remove_series(ALERTS, alert_type)
