import httpx
from prometheus_client import generate_latest


def _refuse(*args):
    raise httpx.ConnectError("connection refused")


def _create_and_check(client, name):
    service_id = client.post("/services", json={"name": name, "url": "https://example.com/"}).json()["id"]
    assert client.post(f"/checks/{service_id}").status_code == 201
    return service_id


def test_recreated_service_alerts_again(client, monkeypatch, caplog):
    monkeypatch.setattr("app.services.checker.fetch_status", _refuse)

    for expected_alerts in (1, 2):
        service_id = _create_and_check(client, "reborn")
        assert caplog.text.count("ALERT service reborn unavailable") == expected_alerts
        assert client.delete(f"/services/{service_id}").status_code == 204


def test_deleted_service_leaves_no_metrics(client, monkeypatch):
    monkeypatch.setattr("app.services.checker.fetch_status", _refuse)
    service_id = _create_and_check(client, "short-lived")
    assert "short-lived" in generate_latest().decode()

    assert client.delete(f"/services/{service_id}").status_code == 204

    assert "short-lived" not in generate_latest().decode()
