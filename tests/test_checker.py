import pytest


@pytest.mark.parametrize("host", ["a..b", "a" * 64 + ".invalid"])
def test_invalid_host_is_recorded_as_down(client, host):
    created = client.post("/services", json={"name": "bad-host", "url": f"http://{host}/"})
    assert created.status_code == 201

    check = client.post(f"/checks/{created.json()['id']}")

    assert check.status_code == 201
    assert check.json()["is_up"] is False
    assert check.json()["error"]
