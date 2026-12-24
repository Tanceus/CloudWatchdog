# CloudWatchdog project status

Verified on 24 December 2026 on Windows, from a fresh clone running in a separate Compose project with different host ports. Commands that were not executed are called out in [RUNBOOK.md](RUNBOOK.md).

## Tests

`.\.venv\Scripts\python -m pytest`: **31 passed** on Python 3.13, with one Starlette TestClient deprecation warning.

There is no frontend test script.

## Frontend

`npm run build` succeeded with Vite 7. `npm audit` reported 0 vulnerabilities.

In a browser, the Overview, Services, and Service detail pages loaded, and adding a service and running a check worked. The Delete button was not clicked.

## Docker

`docker compose up --build -d` built both images and started all six services. The API and PostgreSQL reported healthy, and the Prometheus target was `up`.

## End-to-end

- Checks against a healthy service, an unknown host, and an invalid host (`http://a..b/`) all returned 201. The first was up and the other two were down.
- `watchdog_service_up` kept its values after an API restart.
- With Redis paused, `GET /services` answered in 1.4 seconds and `GET /health` returned 503.
- With the Redis container stopped, both took about 8 seconds. See the limitation in [README.md](README.md).
- Deleting a service removed its series from `/metrics`.
- Grafana loaded the provisioned dashboard.

## Not configured

Deployment is not currently configured. GitHub Actions runs CI. There is no formatter, linter, coverage tool, or migration tool.
