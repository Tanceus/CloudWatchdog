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

The React dashboard reads the existing API for service status, checks, and host usage. Grafana stays the detailed charting tool. The API process is the agent: it probes registered URLs, reads CPU, memory, disk, and process data from the machine it runs on, and writes application metrics.

## Monitoring flow

1. Register a service with `POST /services`.
2. Run a check with `POST /checks/{service_id}`. The API calls the service URL and records status code, response time, and whether the status matched.
3. The check is stored in PostgreSQL. The latest status is cached in Redis.
4. If the service is down, or latency is over its threshold, CloudWatchdog logs an `ALERT` line.
5. Prometheus scrapes `GET /metrics` every 5 seconds.
6. Grafana reads Prometheus and shows service status, latency, failures, CPU, memory, and disk.
7. The dashboard polls `GET /health`, `GET /services`, and `GET /checks/{id}` every 10 seconds.
8. Host thresholds are evaluated whenever `/health` or `/metrics` is served. CPU or memory above 80 percent, or disk above 90 percent, is logged once when the alert starts.

## Dashboard

The UI is a Vite + React app in `frontend/`. It does not invent metrics. Overview, service list, and service detail all call the FastAPI process.

| Page | What it shows |
| --- | --- |
| Overview | API health, service counts, up/down, average latency, recent failed checks, CPU, memory, disk |
| Services | Registered endpoints, status, latency, uptime, and a form that calls `POST /services` |
| Service detail | Current status, response time, recent checks, failures, uptime, and average latency |

With Compose, open http://localhost:8088. For local development, with the API already on port 8000:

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

Copy `.env.example` to `.env` only if you run the API on the host instead of in Compose. Compose sets the same variables itself.

## Prometheus

`prometheus/prometheus.yml` scrapes `http://api:8000/metrics` every 5 seconds.

Metrics include:

- `watchdog_http_requests_total` and `watchdog_http_request_duration_seconds`
- `watchdog_health_checks_total`, `watchdog_health_check_duration_seconds`, `watchdog_failures_total`
- `watchdog_service_up`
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

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

On Linux or macOS, call `.venv/bin/python` instead. Runtime packages are in `requirements.txt`. Pytest is only in `requirements-dev.txt`.

Frontend production build:

```bash
cd frontend
npm install
npm run build
```

Coverage includes service create and delete, validation, successful and failed health checks, the metrics endpoint, and threshold alerts.

## Limitations

- Checks run only when `POST /checks/{service_id}` is called. There is no scheduler.
- CPU, memory, disk, and process metrics describe the API host, not each monitored service.
- Alerts are log lines. There is no email, Slack, or paging.
- The API has no authentication.
- Redis is a cache. PostgreSQL remains the source of truth if Redis is unavailable.
- Tests do not start PostgreSQL or Redis. Those services are verified with Docker Compose.

## Future improvements

- A small scheduled loop for periodic checks
- Alert delivery beyond logs
- Per-target host agents for remote CPU and memory
- API authentication and retention limits for old checks
