import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.database import Base, SessionLocal, engine
from app.models import service as service_model  # noqa: F401
from app.routers import checks, health, metrics, services
from app.services.metrics import REQUEST_COUNT, REQUEST_LATENCY
from app.services.status import restore_status_metrics

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("cloudwatchdog")

KNOWN_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ready")
    with SessionLocal() as db:
        restore_status_metrics(db)
    yield


app = FastAPI(
    title="CloudWatchdog",
    version="1.0.0",
    summary="Lightweight infrastructure and application monitoring",
    lifespan=lifespan,
)


def _path_label(request: Request) -> str:
    """Use the route template, so clients cannot create a new series per URL."""
    route = request.scope.get("route")
    if route is not None:
        return route.path
    # /docs and /openapi.json are fixed paths that set an endpoint but no route.
    return request.url.path if "endpoint" in request.scope else "unmatched"


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    started = time.perf_counter()
    status = 500  # kept when the handler raises
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        path = _path_label(request)
        if path != "/metrics":
            method = request.method if request.method in KNOWN_METHODS else "OTHER"
            REQUEST_COUNT.labels(method=method, path=path, status=str(status)).inc()
            REQUEST_LATENCY.labels(method=method, path=path).observe(time.perf_counter() - started)


app.include_router(services.router)
app.include_router(checks.router)
app.include_router(health.router)
app.include_router(metrics.router)
