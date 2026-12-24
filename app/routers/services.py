from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.service import MonitoredService
from app.schemas.service import ServiceCreate, ServiceRead
from app.services.alerts import forget_service_alerts
from app.services.cache import get_cache
from app.services.metrics import remove_service_metrics
from app.services.status import to_service_read, to_service_reads

router = APIRouter(tags=["services"])


def _get_service_or_404(db: Session, service_id: int) -> MonitoredService:
    service = db.get(MonitoredService, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    return service


@router.post("/services", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
def create_service(payload: ServiceCreate, db: Session = Depends(get_db)) -> ServiceRead:
    service = MonitoredService(
        name=payload.name,
        url=str(payload.url),
        expected_status=payload.expected_status,
        latency_threshold_ms=payload.latency_threshold_ms,
    )
    db.add(service)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Service name already exists") from None
    db.refresh(service)
    return to_service_read(db, service, get_cache())


@router.get("/services", response_model=list[ServiceRead])
def list_services(db: Session = Depends(get_db)) -> list[ServiceRead]:
    services = db.query(MonitoredService).order_by(MonitoredService.id).all()
    return to_service_reads(db, services, get_cache())


@router.get("/services/{service_id}", response_model=ServiceRead)
def get_service(service_id: int, db: Session = Depends(get_db)) -> ServiceRead:
    service = _get_service_or_404(db, service_id)
    return to_service_read(db, service, get_cache())


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(service_id: int, db: Session = Depends(get_db)) -> Response:
    service = _get_service_or_404(db, service_id)
    name = service.name
    db.delete(service)
    db.commit()
    get_cache().delete(service_id)
    remove_service_metrics(name)
    forget_service_alerts(name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
