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


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    path = getattr(route, "path", request.url.path)
    if path != "/metrics":
        REQUEST_COUNT.labels(method=request.method, path=path, status=str(response.status_code)).inc()
        REQUEST_LATENCY.labels(method=request.method, path=path).observe(time.perf_counter() - started)
    return response


app.include_router(services.router)
app.include_router(checks.router)
app.include_router(health.router)
app.include_router(metrics.router)
