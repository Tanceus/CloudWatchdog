from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.service import HealthCheck, MonitoredService
from app.schemas.service import HealthCheckRead
from app.services.alerts import alert_service_check
from app.services.cache import get_cache
from app.services.checker import perform_check
from app.services.metrics import FAILURES, HEALTH_CHECKS, HEALTH_LATENCY, SERVICE_UP

router = APIRouter(tags=["checks"])


def _get_service_or_404(db: Session, service_id: int) -> MonitoredService:
    service = db.get(MonitoredService, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    return service


@router.post("/checks/{service_id}", response_model=HealthCheckRead, status_code=status.HTTP_201_CREATED)
def run_check(service_id: int, db: Session = Depends(get_db)) -> HealthCheck:
    service = _get_service_or_404(db, service_id)
    outcome = perform_check(service.url, service.expected_status)

    row = HealthCheck(
        service_id=service.id,
        status_code=outcome.status_code,
        response_time_ms=outcome.response_time_ms,
        is_up=outcome.is_up,
        error=outcome.error,
        checked_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    result = "up" if outcome.is_up else "down"
    HEALTH_CHECKS.labels(service=service.name, result=result).inc()
    HEALTH_LATENCY.labels(service=service.name).observe(outcome.response_time_ms / 1000)
    SERVICE_UP.labels(service=service.name).set(1 if outcome.is_up else 0)
    if not outcome.is_up:
        FAILURES.labels(service=service.name).inc()

    alert_service_check(
        service.name,
        is_up=outcome.is_up,
        response_time_ms=outcome.response_time_ms,
        latency_threshold_ms=service.latency_threshold_ms,
        error=outcome.error,
    )

    get_cache().set(
        service.id,
        {
            "is_up": outcome.is_up,
            "status_code": outcome.status_code,
            "response_time_ms": outcome.response_time_ms,
            "checked_at": row.checked_at.isoformat(),
        },
    )
    return row


@router.get("/checks/{service_id}", response_model=list[HealthCheckRead])
def list_checks(
    service_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[HealthCheck]:
    _get_service_or_404(db, service_id)
    return (
        db.query(HealthCheck)
        .filter(HealthCheck.service_id == service_id)
        .order_by(HealthCheck.checked_at.desc(), HealthCheck.id.desc())
        .limit(limit)
        .all()
    )
