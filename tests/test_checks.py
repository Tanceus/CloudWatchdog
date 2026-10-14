import httpx

from app.services.checker import perform_check


def _create_service(client, name="billing-api", **overrides):
    payload = {
        "name": name,
        "url": "https://example.com/health",
        "expected_status": 200,
        "latency_threshold_ms": 1000,
    }
    payload.update(overrides)
    response = client.post("/services", json=payload)
    assert response.status_code == 201
    return response.json()


def test_successful_health_check_is_stored(client, monkeypatch):
    service = _create_service(client)

    class Response:
        status_code = 200

    monkeypatch.setattr("app.services.checker.httpx.get", lambda *args, **kwargs: Response())

    created = client.post(f"/checks/{service['id']}")
    assert created.status_code == 201
    body = created.json()
    assert body["is_up"] is True
    assert body["status_code"] == 200
    assert body["error"] is None
    assert body["response_time_ms"] >= 0

    listed = client.get(f"/checks/{service['id']}")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/services/{service['id']}")
    status = fetched.json()["status"]
    assert status["is_up"] is True
    assert status["cached"] is True
    assert fetched.json()["uptime_percent"] == 100.0


def test_connection_failure_is_recorded(client, monkeypatch):
    service = _create_service(client)

    def explode(*args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr("app.services.checker.httpx.get", explode)

    created = client.post(f"/checks/{service['id']}")
    assert created.status_code == 201
    body = created.json()
    assert body["is_up"] is False
    assert body["status_code"] is None
    assert "connection refused" in body["error"]

    fetched = client.get(f"/services/{service['id']}")
    assert fetched.json()["status"]["is_up"] is False
    assert fetched.json()["uptime_percent"] == 0.0


def test_unexpected_status_code_marks_service_down(client, monkeypatch):
    service = _create_service(client, expected_status=200)

    class Response:
        status_code = 503

    monkeypatch.setattr("app.services.checker.httpx.get", lambda *args, **kwargs: Response())
    created = client.post(f"/checks/{service['id']}")
    assert created.status_code == 201
    assert created.json()["is_up"] is False
    assert "503" in created.json()["error"]


def test_check_unknown_service_returns_404(client):
    assert client.post("/checks/404").status_code == 404
    assert client.get("/checks/404").status_code == 404


def test_perform_check_measures_a_real_response(monkeypatch):
    class Response:
        status_code = 201

    monkeypatch.setattr("app.services.checker.httpx.get", lambda *args, **kwargs: Response())
    outcome = perform_check("https://example.com", expected_status=201)
    assert outcome.is_up is True
    assert outcome.status_code == 201


def test_delete_removes_checks(client, monkeypatch):
    service = _create_service(client)

    class Response:
        status_code = 200

    monkeypatch.setattr("app.services.checker.httpx.get", lambda *args, **kwargs: Response())
    assert client.post(f"/checks/{service['id']}").status_code == 201

    assert client.delete(f"/services/{service['id']}").status_code == 204
    assert client.get(f"/checks/{service['id']}").status_code == 404
