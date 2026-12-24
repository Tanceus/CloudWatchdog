# CloudWatchdog runbook

How to run this repository on a machine. The full stack, tests, and frontend build were last checked on 24 December 2026 on Windows with Python 3.13, Node.js 22.23, and Docker Compose v5.3.1. Notes about a "last check" of individual commands refer to 24 September 2026.

There are no accounts or API keys. PostgreSQL, Redis, and Grafana use the demo credentials in `docker-compose.yml`.

## 1. Prerequisites

| Software | Used here |
| --- | --- |
| Python 3.12 or newer | 3.13.0 for tests; the API image is Python 3.12 |
| Node.js 20.19+ or 22.12+, and npm | Node 22.23.2 and npm 10.5.2; the dashboard image uses Node 20 |
| Docker Desktop with Compose v2 | Docker 29.7.2, Compose v5.3.1 |

Docker Desktop must be running before any `docker compose` command. If `docker info` fails, start Docker Desktop and wait until that command succeeds.

## 2. Initial setup

```powershell
git clone <your-repo-url>
cd CloudWatchdog
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
cd frontend
npm install
cd ..
copy .env.example .env
```

`copy .env.example .env` was not run. `docker-compose.yml` does not use any value from `.env`. Create `.env` only when you run the API on the host against Postgres and Redis on `localhost`. The venv, `pip install`, and `npm install` were already present and were not repeated in the last check.

The API creates tables on startup. There is no migration tool.

On macOS or Linux the virtualenv activate path is `.venv/bin/activate` and the Python binary is `.venv/bin/python`. Those paths were not executed on this Windows machine.

## 3. Run locally

Use this when you want the API and dashboard on the host, with Postgres and Redis still in Docker.

```powershell
docker compose up -d postgres redis
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm run dev
```

`uvicorn` and `npm run dev` were not started in the last check because Compose was already serving the API on port 8000 and the dashboard on port 8088.

| What | URL |
| --- | --- |
| Dashboard dev server | http://localhost:5173 |
| API docs | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

Vite proxies `/api` to `http://localhost:8000`.

## 4. Docker

From the repository root. This is the path used for the smoke test.

```powershell
docker compose up --build
docker compose up -d
docker compose ps
docker compose logs api
docker compose logs -f api
docker compose restart dashboard
docker compose build
docker compose pull
docker compose down
docker compose down -v
```

Verified in the last check: `docker compose ps`, `docker compose logs api`, `docker compose build`, and `docker compose up -d`.

`docker compose logs -f` follows until you press Ctrl+C. It was not left running.

`docker compose restart`, `docker compose pull`, `docker compose down`, and `docker compose down -v` were not executed. `down -v` deletes the Postgres volume. `docker compose restart --help` and `docker compose down --help` on this machine accept those subcommands.

| Service | URL |
| --- | --- |
| Dashboard | http://localhost:8088 |
| API docs | http://localhost:8000/docs |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (`admin` / `admin`) |

Inside Compose, a monitored URL must be reachable from the API container, for example `http://prometheus:9090/-/healthy`. `localhost` inside that container is the API container itself.

## 5. Testing

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m pytest tests/test_services.py
.\.venv\Scripts\python -m pytest tests/test_checks.py::test_connection_failure_is_recorded
```

There is no frontend test script and no coverage configuration. `npm test` is not a script in `frontend/package.json`.

## 6. Development commands

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
cd frontend
npm run dev
npm run build
docker compose logs api
docker compose logs dashboard
```

There is no formatter, linter, or migration command in this repository. Tables are created by SQLAlchemy when the API starts.

`npm run build` was run successfully. The local `uvicorn` and `npm run dev` processes were not started during the last check.

## 7. API testing

No authentication header is required. In PowerShell, keep the JSON in single quotes so the shell does not strip the double quotes.

Health:

```powershell
curl.exe -sS http://localhost:8000/health
```

List services:

```powershell
curl.exe -sS http://localhost:8000/services
```

Create a service:

```powershell
curl.exe -sS -X POST http://localhost:8000/services -H "Content-Type: application/json" -d '{"name":"prometheus","url":"http://prometheus:9090/-/healthy","expected_status":200,"latency_threshold_ms":1000}'
```

Run a check and read it back:

```powershell
curl.exe -sS -X POST http://localhost:8000/checks/1
curl.exe -sS http://localhost:8000/checks/1
```

Metrics:

```powershell
curl.exe -sS http://localhost:8000/metrics
```

The same health and service calls work through the dashboard proxy at `http://localhost:8088/api/health` and `http://localhost:8088/api/services`.

## 8. Debugging

**Port already in use.** `netstat -ano | findstr :8088` shows the process. This project publishes the dashboard on 8088 because 8080 was already taken. Change the host port in `docker-compose.yml` or stop the other process.

**Docker is not running.** `docker info` fails with a pipe error. Start Docker Desktop and run `docker info` again.

**Database unavailable.** `docker compose ps` should show `postgres` healthy. `docker compose logs postgres` shows startup errors. The API waits for `pg_isready` before it starts.

**Redis unavailable.** `docker compose exec redis redis-cli ping` should print `PONG`. If Redis is down, `GET /health` reports redis `error` and HTTP 503. Requests take about 1 second longer if Redis hangs, and several seconds longer if its container is stopped. Service rows still live in Postgres. The cache calls log a warning and continue.

**Dashboard cannot reach the API.** Open `http://localhost:8088/api/health`. A connection error means the `dashboard` service cannot see `api`. Check `docker compose ps` and `docker compose logs dashboard`. For `npm run dev`, the API must be on port 8000 because `frontend/vite.config.js` proxies `/api` there.

**Missing environment variable.** Compose sets `DATABASE_URL` and `REDIS_URL` itself. A host-run API without them uses the defaults in `app/config.py`, which point at `localhost`. Copy `.env.example` to `.env` for that case.

**Dependency install failed.** Recreate the venv with `python -m venv .venv` and run `python -m pip install -r requirements.txt -r requirements-dev.txt`. In `frontend/`, delete `node_modules` and run `npm install` again.

**Another device cannot connect.** Ports are published on `127.0.0.1` on purpose. The stack uses demo passwords and has no login.

## 9. Shutdown

Stop a host API or Vite process with Ctrl+C in that terminal.

```powershell
docker compose stop
docker compose down
docker compose down -v
```

`stop` keeps containers. `down` removes containers and the network. `down -v` also deletes the `postgres_data` volume and stored checks. These three were not executed in the last check so the demo stack stayed up. `docker compose stop --help` and `docker compose down --help` accept them on this Compose version.

## 10. Deployment

Deployment is not currently configured.

There is no cloud account or production host in this repository. GitHub Actions runs the backend tests, the frontend build, and `docker compose build` on every push and pull request. It does not deploy anything. `docker compose up --build` is the only supported way to run the full stack.

## 11. Project structure

| Path | Role |
| --- | --- |
| `app/main.py` | FastAPI app, request metrics, table creation |
| `app/routers/` | HTTP routes for services, checks, health, and metrics |
| `app/models/` | Postgres tables |
| `app/services/` | HTTP probe, Redis cache, alerts, Prometheus metrics |
| `app/monitoring/` | CPU, memory, disk, and process snapshot via psutil |
| `tests/` | Pytest. SQLite and an in-memory cache |
| `frontend/` | React dashboard |
| `prometheus/` | Scrape config |
| `grafana/` | Datasource and dashboard files |
| `docker-compose.yml` | API, Postgres, Redis, Prometheus, Grafana, dashboard |
| `requirements.txt` | API dependencies |
| `requirements-dev.txt` | Test packages |

## 12. 5-Minute Interview Demo

1. Start Docker Desktop, then run `docker compose up -d` in this folder.
2. Open http://localhost:8088. Show overall status, UP/DOWN counts, and CPU, memory, and disk.
3. Open Services. The list is live API data. Open a service and click **Run check**.
4. Open http://localhost:8000/docs and show `POST /services` and `POST /checks/{service_id}`.
5. Open http://localhost:3000 (`admin` / `admin`) and the CloudWatchdog dashboard for the Prometheus charts.
6. Show the architecture diagram in `README.md`.
7. Run `.\.venv\Scripts\python -m pytest` and point at `tests/`.
8. One design choice to explain: checks are stored in Postgres, Redis only caches the latest status, and Grafana reads Prometheus rather than the API database.
