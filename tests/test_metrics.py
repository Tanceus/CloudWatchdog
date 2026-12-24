import logging

from app.monitoring.system import SystemSnapshot, collect_system_snapshot
from app.services.alerts import alert_service_check, evaluate_system_alerts, reset_alert_state
from app.services.metrics import ALERTS


def _alert_value(alert_type: str) -> float:
    return ALERTS.labels(alert_type=alert_type)._value.get()


def test_metrics_endpoint_exposes_watchdog_series(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    body = response.text
    for name in (
        "watchdog_http_requests_total",
        "watchdog_http_request_duration_seconds",
        "watchdog_cpu_percent",
        "watchdog_memory_percent",
        "watchdog_disk_percent",
        "watchdog_process_count",
        "watchdog_alerts_total",
    ):
        assert name in body


def test_health_reports_dependencies_and_system(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["redis"] == "ok"
    assert 0 <= body["system"]["cpu_percent"] <= 100
    assert 0 <= body["system"]["memory_percent"] <= 100
    assert 0 <= body["system"]["disk_percent"] <= 100
    assert body["system"]["process_count"] > 0
    assert body["system"]["processes"]


def test_system_snapshot_ranges():
    snapshot = collect_system_snapshot()
    assert 0 <= snapshot.cpu_percent <= 100
    assert 0 <= snapshot.memory_percent <= 100
    assert 0 <= snapshot.disk_percent <= 100
    assert snapshot.process_count > 0


def test_threshold_alerts_log_once(caplog):
    reset_alert_state()
    caplog.set_level(logging.WARNING)
    hot = SystemSnapshot(cpu_percent=95, memory_percent=91, disk_percent=97, process_count=1, processes=[])
    cool = SystemSnapshot(cpu_percent=10, memory_percent=10, disk_percent=10, process_count=1, processes=[])

    before_cpu = _alert_value("cpu")
    evaluate_system_alerts(hot)
    evaluate_system_alerts(hot)
    assert _alert_value("cpu") == before_cpu + 1
    assert "CPU usage" in caplog.text
    assert "memory usage" in caplog.text
    assert "disk usage" in caplog.text

    evaluate_system_alerts(cool)
    evaluate_system_alerts(hot)
    assert _alert_value("cpu") == before_cpu + 2


def test_service_down_and_latency_alerts(caplog):
    reset_alert_state()
    caplog.set_level(logging.WARNING)
    before = _alert_value("service_down:payments")
    alert_service_check(
        "payments",
        is_up=False,
        response_time_ms=2500,
        latency_threshold_ms=500,
        error="connection refused",
    )
    alert_service_check(
        "payments",
        is_up=False,
        response_time_ms=2500,
        latency_threshold_ms=500,
        error="connection refused",
    )
    assert _alert_value("service_down:payments") == before + 1
    assert _alert_value("latency:payments") == 1
    assert "payments unavailable" in caplog.text
    assert "latency" in caplog.text


def test_failed_check_increments_failure_metric(client, monkeypatch):
    created = client.post("/services", json={"name": "down-api", "url": "https://example.com/health"})
    service_id = created.json()["id"]

    def explode(*args, **kwargs):
        import httpx

        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr("app.services.checker.fetch_status", explode)
    assert client.post(f"/checks/{service_id}").status_code == 201

    metrics = client.get("/metrics")
    assert 'watchdog_failures_total{service="down-api"}' in metrics.text
    assert 'watchdog_service_up{service="down-api"} 0.0' in metrics.text
