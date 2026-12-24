"""Build API responses that include cached status and uptime."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.service import HealthCheck, MonitoredService
from app.schemas.service import ServiceRead, ServiceStatus
from app.services.cache import StatusCache
from app.services.metrics import SERVICE_UP


def uptime_percent(db: Session, service_id: int) -> float | None:
    total = db.query(HealthCheck).filter(HealthCheck.service_id == service_id).count()
    if total == 0:
        return None
    up = (
        db.query(HealthCheck)
        .filter(HealthCheck.service_id == service_id, HealthCheck.is_up.is_(True))
        .count()
    )
    return round(100.0 * up / total, 2)


def latest_status(db: Session, service_id: int, cached: dict | None) -> ServiceStatus | None:
    if cached is not None:
        return ServiceStatus(**cached, cached=True)

    row = (
        db.query(HealthCheck)
        .filter(HealthCheck.service_id == service_id)
        .order_by(HealthCheck.checked_at.desc(), HealthCheck.id.desc())
        .first()
    )
    if row is None:
        return None
    return ServiceStatus(
        is_up=row.is_up,
        status_code=row.status_code,
        response_time_ms=row.response_time_ms,
        checked_at=row.checked_at,
        cached=False,
    )


def to_service_reads(db: Session, services: list[MonitoredService], cache: StatusCache) -> list[ServiceRead]:
    cached = cache.get_many([service.id for service in services])
    payloads = []
    for service in services:
        payload = ServiceRead.model_validate(service)
        payload.status = latest_status(db, service.id, cached.get(service.id))
        payload.uptime_percent = uptime_percent(db, service.id)
        payloads.append(payload)
    return payloads


def to_service_read(db: Session, service: MonitoredService, cache: StatusCache) -> ServiceRead:
    return to_service_reads(db, [service], cache)[0]


def restore_status_metrics(db: Session) -> None:
    """Refill the status gauge from stored checks, because metrics do not survive a restart."""
    latest_ids = select(func.max(HealthCheck.id)).group_by(HealthCheck.service_id)
    rows = db.execute(
        select(MonitoredService.name, HealthCheck.is_up).join(HealthCheck.service).where(HealthCheck.id.in_(latest_ids))
    )
    for name, is_up in rows:
        SERVICE_UP.labels(service=name).set(1 if is_up else 0)
