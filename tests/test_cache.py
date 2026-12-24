import socket
import threading
import time

import pytest

from app.services.cache import RedisStatusCache


@pytest.fixture()
def hung_redis():
    """Accepts connections but never replies, like a paused Redis."""
    listener = socket.create_server(("127.0.0.1", 0))
    accepted = []

    def hold(connection):
        time.sleep(30)
        connection.close()

    def serve():
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            accepted.append(connection)
            threading.Thread(target=hold, args=(connection,), daemon=True).start()

    threading.Thread(target=serve, daemon=True).start()
    yield f"redis://127.0.0.1:{listener.getsockname()[1]}/0", accepted
    listener.close()


def test_hung_redis_falls_back_to_database_quickly(client, monkeypatch, hung_redis):
    url, accepted = hung_redis
    monkeypatch.setattr("app.services.checker.fetch_status", lambda *args: 200)
    for name in ("one", "two", "three"):
        created = client.post("/services", json={"name": name, "url": "https://example.com/"})
        client.post(f"/checks/{created.json()['id']}")
    monkeypatch.setattr("app.services.cache._cache", RedisStatusCache(url, 60))

    started = time.perf_counter()
    response = client.get("/services")
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert [item["status"]["is_up"] for item in response.json()] == [True, True, True]
    assert [item["status"]["cached"] for item in response.json()] == [False, False, False]
    assert elapsed < 15  # well under the 30 seconds each connection hangs, even on a slow machine
    assert len(accepted) == 1  # one lookup for the whole list, not one per service
