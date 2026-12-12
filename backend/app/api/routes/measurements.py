from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.schemas.measurement import MeasurementOut
from backend.app.services import measurement_service

router = APIRouter(prefix="/measurements", tags=["measurements"])


@router.get("", response_model=list[MeasurementOut])
def list_measurements(
    device_id: int | None = Query(default=None),
    metric: str | None = Query(default=None),
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return measurement_service.list_measurements(
        db, device_id=device_id, metric=metric, start=start, end=end, limit=limit, offset=offset
    )


@router.get("/latest", response_model=list[MeasurementOut])
def latest_measurements(limit: int = Query(default=20, ge=1, le=200), db: Session = Depends(get_db)):
    return measurement_service.latest_measurements(db, limit=limit)
