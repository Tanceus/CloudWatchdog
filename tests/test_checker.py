import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import pytest

from app.services.checker import perform_check


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        try:
            if self.path == "/slow-headers":
                self.wfile.write(b"HTTP/1.1 200 OK\r\n")
                self._drip(b"X-Drip: 1\r\n")
            elif self.path == "/slow-body":
                self.send_response(200)
                self.send_header("Content-Length", "60")
                self.end_headers()
                self._drip(b"x")
            elif self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/created")
                self.end_headers()
            else:
                self.send_response(201 if self.path == "/created" else 200)
                self.send_header("Content-Length", "0")
                self.end_headers()
        except OSError:
            pass  # the checker hung up, which is what the slow cases expect

    def _drip(self, chunk):
        for _ in range(60):
            self.wfile.write(chunk)
            self.wfile.flush()
            time.sleep(0.5)


@pytest.fixture(scope="module")
def server_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.parametrize("host", ["a..b", "a" * 64 + ".invalid"])
def test_invalid_host_is_recorded_as_down(client, host):
    created = client.post("/services", json={"name": "bad-host", "url": f"http://{host}/"})
    assert created.status_code == 201

    check = client.post(f"/checks/{created.json()['id']}")

    assert check.status_code == 201
    assert check.json()["is_up"] is False
    assert check.json()["error"]


def test_real_response_after_redirect(server_url):
    outcome = perform_check(f"{server_url}/redirect", expected_status=201, timeout=10)
    assert outcome.is_up is True
    assert outcome.status_code == 201
    assert outcome.response_time_ms > 0


def test_timeout_limits_the_whole_check(server_url):
    # Each header arrives within the timeout, but the response as a whole does not.
    outcome = perform_check(f"{server_url}/slow-headers", expected_status=200, timeout=1)
    assert outcome.is_up is False
    assert outcome.status_code is None
    assert "timed out after 1" in outcome.error


def test_slow_body_does_not_hold_up_the_check(server_url):
    outcome = perform_check(f"{server_url}/slow-body", expected_status=200, timeout=10)
    assert outcome.is_up is True  # reading the 30 second body would time out


def test_latency_excludes_client_setup(server_url, monkeypatch):
    # Setup moves a fake clock forward, so the result does not depend on machine speed.
    setup_seconds = 0

    class SlowToBuildClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            nonlocal setup_seconds
            setup_seconds = 1000
            super().__init__(*args, **kwargs)

    clock = SimpleNamespace(perf_counter=lambda: time.perf_counter() + setup_seconds)
    monkeypatch.setattr("app.services.checker.time", clock)
    monkeypatch.setattr("app.services.checker.httpx.AsyncClient", SlowToBuildClient)
    outcome = perform_check(f"{server_url}/", expected_status=200, timeout=30)
    assert outcome.is_up is True
    assert outcome.response_time_ms < 1000 * 1000
