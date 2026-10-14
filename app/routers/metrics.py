from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.monitoring.system import collect_system_snapshot
from app.services.alerts import evaluate_system_alerts
from app.services.metrics import update_system_gauges

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
def metrics() -> Response:
    snapshot = collect_system_snapshot()
    update_system_gauges(
        snapshot.cpu_percent,
        snapshot.memory_percent,
        snapshot.disk_percent,
        snapshot.process_count,
    )
    evaluate_system_alerts(snapshot)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
