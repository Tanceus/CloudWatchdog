def test_create_and_get_service(client):
    created = client.post(
        "/services",
        json={
            "name": "billing-api",
            "url": "https://example.com/health",
            "expected_status": 200,
            "latency_threshold_ms": 800,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "billing-api"
    assert body["url"] == "https://example.com/health"
    assert body["expected_status"] == 200
    assert body["latency_threshold_ms"] == 800
    assert body["uptime_percent"] is None

    fetched = client.get(f"/services/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "billing-api"


def test_list_services(client):
    client.post("/services", json={"name": "one", "url": "https://example.com/one"})
    client.post("/services", json={"name": "two", "url": "https://example.com/two"})

    response = client.get("/services")
    assert response.status_code == 200
    names = [item["name"] for item in response.json()]
    assert names == ["one", "two"]


def test_delete_service(client):
    created = client.post("/services", json={"name": "gone", "url": "https://example.com/gone"})
    service_id = created.json()["id"]

    deleted = client.delete(f"/services/{service_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing = client.get(f"/services/{service_id}")
    assert missing.status_code == 404


def test_duplicate_service_name_is_rejected(client):
    payload = {"name": "api", "url": "https://example.com/health"}
    assert client.post("/services", json=payload).status_code == 201
    conflict = client.post("/services", json=payload)
    assert conflict.status_code == 409


def test_unknown_service_returns_404(client):
    assert client.get("/services/999").status_code == 404
    assert client.delete("/services/999").status_code == 404


def test_service_validation(client):
    blank_name = client.post("/services", json={"name": "   ", "url": "https://example.com"})
    assert blank_name.status_code == 422

    bad_url = client.post("/services", json={"name": "bad", "url": "not-a-url"})
    assert bad_url.status_code == 422

    bad_status = client.post(
        "/services",
        json={"name": "status", "url": "https://example.com", "expected_status": 99},
    )
    assert bad_status.status_code == 422

    bad_latency = client.post(
        "/services",
        json={"name": "latency", "url": "https://example.com", "latency_threshold_ms": 0},
    )
    assert bad_latency.status_code == 422
