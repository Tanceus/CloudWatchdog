from pathlib import Path

import yaml

COMPOSE_FILE = Path(__file__).resolve().parents[1] / "docker-compose.yml"


def test_published_ports_only_listen_on_localhost():
    services = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))["services"]
    ports = [(name, str(port)) for name, service in services.items() for port in service.get("ports", [])]

    assert ports
    exposed = [(name, port) for name, port in ports if not port.startswith("127.0.0.1:")]
    assert exposed == []
