from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.monitoring.system import collect_system_snapshot
from app.services.alerts import evaluate_system_alerts
from app.services.cache import get_cache
from app.services.metrics import update_system_gauges

router = APIRouter(tags=["health"])


def _database_ok(db: Session) -> bool:
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@router.get("/health")
def health(db: Session = Depends(get_db)) -> Response:
    snapshot = collect_system_snapshot()
    update_system_gauges(
        snapshot.cpu_percent,
        snapshot.memory_percent,
        snapshot.disk_percent,
        snapshot.process_count,
    )
    evaluate_system_alerts(snapshot)

    database_ok = _database_ok(db)
    redis_ok = get_cache().ping()
    ready = database_ok and redis_ok
    body = {
        "status": "ok" if ready else "degraded",
        "database": "ok" if database_ok else "error",
        "redis": "ok" if redis_ok else "error",
        "system": {
            "cpu_percent": snapshot.cpu_percent,
            "memory_percent": snapshot.memory_percent,
            "disk_percent": snapshot.disk_percent,
            "process_count": snapshot.process_count,
            "processes": [
                {"pid": proc.pid, "name": proc.name, "memory_percent": proc.memory_percent}
                for proc in snapshot.processes
            ],
        },
    }
    return JSONResponse(content=body, status_code=200 if ready else 503)
