# CloudWatchdog

CloudWatchdog is a small monitoring service. It checks HTTP endpoints, stores the results, caches the latest status, and exposes host and application metrics for Prometheus and Grafana.

It is a portfolio project for APIs, PostgreSQL, Redis, Docker, and observability. It is not a full monitoring platform.

Setup, run, test, and troubleshooting commands are in [RUNBOOK.md](RUNBOOK.md).

## Architecture

```mermaid
flowchart TD
    UI[React dashboard] --> API[CloudWatchdog API]
    S[Monitored HTTP service] --> API
    API --> F[FastAPI]
    F --> PG[(PostgreSQL)]
    F --> RD[(Redis)]
    F --> MET["/metrics"]
    MET --> PR[Prometheus]
    PR --> GR[Grafana]
```

The React dashboard reads the existing API for service status, checks, and host usage. Grafana stays the detailed charting tool. The API process is the agent: it probes registered URLs, reads CPU, memory, disk, and process data from where it runs, and writes application metrics. In Docker, CPU and memory describe the Docker host, while process data covers only the API container.

## Monitoring flow

1. Register a service with `POST /services`.
2. Run a check with `POST /checks/{service_id}`. The API calls the service URL and records status code, response time, and whether the status matched. Response time runs from the start of the request to the response headers, including any redirects. `CHECK_TIMEOUT_SECONDS` limits the whole check.
3. The check is stored in PostgreSQL. The latest status is cached in Redis.
4. If the service is down, or latency is over its threshold, CloudWatchdog logs an `ALERT` line when the problem starts. It does not repeat the line until the service has recovered and failed again.
5. Prometheus scrapes `GET /metrics` every 5 seconds.
6. Grafana reads Prometheus and shows service status, CloudWatchdog's own API latency, health-check failures, CPU, memory, and disk. Latency of monitored services is in the React dashboard.
7. Each dashboard page refreshes every 10 seconds. Overview reads `/health`, `/services`, and `/checks/{id}`. Services reads `/services`. Service detail reads `/services/{id}` and `/checks/{id}`.
8. Host thresholds are evaluated whenever `/health` or `/metrics` is served. CPU or memory above 80 percent, or disk above 90 percent, is logged once when the alert starts.

## Dashboard

The UI is a Vite + React app in `frontend/`. It does not invent metrics. Overview, service list, and service detail all call the FastAPI process.

| Page | What it shows |
| --- | --- |
| Overview | API health, service counts, up/down, average latency, recent failed checks, CPU, memory, disk |
| Services | Registered endpoints, status, latency, uptime, and a form that calls `POST /services` |
| Service detail | Current status, response time, recent checks, failures, uptime, and average latency |

With Compose, open http://localhost:8088. For local development, use Node.js 20.19+ or 22.12+ with the API already on port 8000:

```bash
cd frontend
npm install
npm run dev
```

Vite proxies `/api` to `http://localhost:8000`.

![Overview](docs/screenshots/overview.png)

![Services](docs/screenshots/services.png)

![Service detail](docs/screenshots/service-detail.png)

Grafana remains at http://localhost:3000 for time-series charts. The nav link opens it in a new tab.

## API

Interactive docs are at [http://localhost:8000/docs](http://localhost:8000/docs) after the stack is up.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/services` | Register a service |
| `GET` | `/services` | List services, latest status, and uptime |
| `GET` | `/services/{id}` | Fetch one service |
| `DELETE` | `/services/{id}` | Delete a service and its checks |
| `POST` | `/checks/{service_id}` | Probe the service and store the result |
| `GET` | `/checks/{service_id}` | List recent checks (`limit` 1–200, default 50) |
| `GET` | `/health` | API, database, Redis, and host snapshot |
| `GET` | `/metrics` | Prometheus text format |

Create a service. Inside Docker, use a hostname on the Compose network. The API container performs the HTTP call.

```bash
curl -X POST http://localhost:8000/services \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"prometheus\",\"url\":\"http://prometheus:9090/-/healthy\",\"expected_status\":200,\"latency_threshold_ms\":1000}"
```

Run a check:

```bash
curl -X POST http://localhost:8000/checks/1
```

Uptime is the percent of stored checks that matched the expected status code.

## Docker setup

```bash
docker compose up --build
```

| Service | URL | Notes |
| --- | --- | --- |
| API | http://localhost:8000 | FastAPI |
| PostgreSQL | `localhost:5432` | user `watchdog`, password `watchdog`, database `watchdog` |
| Redis | `localhost:6379` | status cache, 60 second TTL |
| Prometheus | http://localhost:9090 | scrapes `api:8000` |
| Grafana | http://localhost:3000 | user `admin`, password `admin` |
| Dashboard | http://localhost:8088 | React UI, proxies `/api` to the API |

Every port is published on `127.0.0.1` only, because the stack uses demo passwords and the API has no login.

Copy `.env.example` to `.env` only if you run the API on the host instead of in Compose. Compose sets the same variables itself.

## Prometheus

`prometheus/prometheus.yml` scrapes `http://api:8000/metrics` every 5 seconds.

Metrics include:

- `watchdog_http_requests_total` and `watchdog_http_request_duration_seconds`
- `watchdog_health_checks_total`, `watchdog_health_check_duration_seconds`, `watchdog_failures_total`
- `watchdog_service_up`, restored from the latest stored check when the API starts
- `watchdog_cpu_percent`, `watchdog_memory_percent`, `watchdog_disk_percent`, `watchdog_process_count`
- `watchdog_alerts_total`

Open http://localhost:9090/targets and confirm the `cloudwatchdog` target is `UP`.

Example query:

```promql
watchdog_service_up
```

## Grafana

Datasource and dashboard files are provisioned on startup:

- `grafana/provisioning/datasources/datasource.yml`
- `grafana/provisioning/dashboards/dashboards.yml`
- `grafana/dashboards/cloudwatchdog.json`

Open http://localhost:3000, sign in as `admin` / `admin`, and open the **CloudWatchdog** dashboard.

The dashboard shows:

- service status (`watchdog_service_up`)
- API request latency (95th percentile)
- health-check failures
- CPU, memory, and disk gauges

To import the dashboard by hand, use **Dashboards → New → Import** and upload `grafana/dashboards/cloudwatchdog.json`. The Prometheus datasource UID is `prometheus`.

## Testing

Tests use SQLite and an in-memory cache so they do not need Docker.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

On Linux or macOS, call `.venv/bin/python` instead. Runtime packages are in `requirements.txt`. Test-only packages are in `requirements-dev.txt`.

Frontend production build:

```bash
cd frontend
npm install
npm run build
```

Coverage includes service create and delete, validation, successful and failed health checks, total check timeouts, a Redis server that hangs, the metrics endpoint, threshold alerts, and the Compose port bindings.

## Limitations

- Checks run only when `POST /checks/{service_id}` is called. There is no scheduler.
- CPU, memory, disk, and process metrics describe where the API runs, not each monitored service.
- Alerts are log lines. There is no email, Slack, or paging.
- The API has no authentication, and it will request any URL it is given, including internal addresses. Do not expose it to an untrusted network.
- Redis is a cache. If Redis is unavailable, statuses come from PostgreSQL and `/health` returns 503. If its container is stopped, requests can take several seconds because the hostname lookup has no timeout.
- Counters in `/metrics` reset when the API restarts.
- Tests do not start PostgreSQL or Redis. Those services are verified with Docker Compose.

## Future improvements

- A small scheduled loop for periodic checks
- Alert delivery beyond logs
- Per-target host agents for remote CPU and memory
- API authentication and retention limits for old checks
