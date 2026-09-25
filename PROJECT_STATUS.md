# CloudWatchdog project status

Verified on 24 September 2026 in this working copy. Commands that were not executed are called out in [RUNBOOK.md](RUNBOOK.md).

## Tests

`.\.venv\Scripts\python -m pytest` — **18 passed**, one Starlette TestClient deprecation warning.

`.\.venv\Scripts\python -m pytest tests/test_services.py tests/test_checks.py::test_connection_failure_is_recorded` — **7 passed**.

There is no frontend test script.

## Frontend build

`npm run build` in `frontend/` succeeded. Vite wrote `dist/index.html`, CSS, and JS.

## Docker

`docker compose build` succeeded for `cloudwatchdog-api` and `cloudwatchdog-dashboard`.

`docker compose up -d` left every service up:

| Service | Status |
| --- | --- |
| api | healthy, port 8000 |
| postgres | healthy, port 5432 |
| redis | up, port 6379. `redis-cli ping` returned `PONG` |
| prometheus | up, port 9090. Target `http://api:8000/metrics` was `up` |
| grafana | up, port 3000 |
| dashboard | up, port 8088 |

`docker compose logs --tail 3 api` showed recent HTTP 200 lines. `docker compose down`, `down -v`, `stop`, `restart`, and `pull` were not run.

## End-to-end

- `GET /health` returned 200, database `ok`, redis `ok`.
- `GET /services` returned prometheus (up), missing (down), and grafana (up).
- `POST /services` with the existing name `prometheus` returned 409.
- `POST /services` created `smoke-check` (201). `POST /checks/6` returned up, HTTP 200, 438.78 ms. `DELETE /services/6` returned 204, then `GET` returned 404.
- `GET /metrics` included `watchdog_cpu_percent`.
- `GET http://localhost:8088/` and `GET http://localhost:8088/api/health` both returned 200.

## Repository

`git status` returned `fatal: not a git repository`. No `.env` file is present. Demo passwords live only in `docker-compose.yml` and `.env.example`. No third-party API keys are used.

## Not configured

Deployment is not currently configured. There is no formatter, linter, coverage tool, or migration tool.
