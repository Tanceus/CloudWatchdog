from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app.main import app


def _count(method, path, status):
    labels = {"method": method, "path": path, "status": status}
    return REGISTRY.get_sample_value("watchdog_http_requests_total", labels) or 0


def test_unhandled_errors_are_counted_as_500(client, monkeypatch):
    def crash(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.routers.checks.perform_check", crash)
    service_id = client.post("/services", json={"name": "crash", "url": "https://example.com/"}).json()["id"]
    before = _count("POST", "/checks/{service_id}", "500")

    response = TestClient(app, raise_server_exceptions=False).post(f"/checks/{service_id}")

    assert response.status_code == 500
    assert _count("POST", "/checks/{service_id}", "500") == before + 1


def test_unknown_paths_and_methods_share_one_series(client):
    before = _count("GET", "unmatched", "404")

    client.get("/scan-one")
    client.get("/scan-two")
    client.request("MADEUP", "/scan-three")

    assert _count("GET", "unmatched", "404") == before + 2
    assert _count("OTHER", "unmatched", "404") >= 1
    assert "/scan-" not in client.get("/metrics").text


def test_docs_keep_their_own_path(client):
    before = _count("GET", "/docs", "200")
    client.get("/docs")
    assert _count("GET", "/docs", "200") == before + 1
