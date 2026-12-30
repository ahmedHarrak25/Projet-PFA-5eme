# =============================================================================
# routes/measurements.py — Consultation des mesures (utilisée par le monitoring)
# -----------------------------------------------------------------------------
#   GET /api/v1/measurements?device_id=2&metric=temperature&start=...&end=...&limit=100&offset=0
#   GET /api/v1/measurements/latest?limit=20
# Query(..., ge=1, le=1000) : FastAPI refuse (422) une valeur hors de [1, 1000].
# =============================================================================

from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.schemas.measurement import MeasurementOut
from backend.app.services import measurement_service
from backend.app.db.models import User, Measurement
from backend.app.services.auth_service import current_user, visible_device_ids, require_device_access
from sqlalchemy import select, desc

router = APIRouter(prefix="/measurements", tags=["measurements"])


@router.get("", response_model=list[MeasurementOut])
def list_measurements(
    device_id: int | None = Query(default=None),
    metric: str | None = Query(default=None),
    start: datetime | None = Query(default=None),  # début de période (date ISO)
    end: datetime | None = Query(default=None),    # fin de période
    limit: int = Query(default=100, ge=1, le=1000),  # nombre max de résultats
    offset: int = Query(default=0, ge=0),            # nombre de résultats à sauter (pagination)
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if device_id is not None:
        require_device_access(db, user, device_id)
    allowed = visible_device_ids(db, user)
    if allowed is not None:
        stmt = select(Measurement).where(Measurement.device_id.in_(allowed))
        if device_id is not None:
            stmt = stmt.where(Measurement.device_id == device_id)
        if metric:
            stmt = stmt.where(Measurement.metric == metric)
        if start:
            stmt = stmt.where(Measurement.measured_at >= start)
        if end:
            stmt = stmt.where(Measurement.measured_at <= end)
        return list(db.scalars(stmt.order_by(desc(Measurement.measured_at), desc(Measurement.id)).limit(limit).offset(offset)))
    return measurement_service.list_measurements(
        db, device_id=device_id, metric=metric, start=start, end=end, limit=limit, offset=offset
    )


@router.get("/latest", response_model=list[MeasurementOut])
def latest_measurements(limit: int = Query(default=20, ge=1, le=200), db: Session = Depends(get_db),
                        user: User = Depends(current_user)):
    allowed = visible_device_ids(db, user)
    if allowed is not None:
        stmt = select(Measurement).where(Measurement.device_id.in_(allowed)).order_by(
            desc(Measurement.measured_at), desc(Measurement.id)).limit(limit)
        return list(db.scalars(stmt))
    return measurement_service.latest_measurements(db, limit=limit)

from pydantic import BaseModel

class SeriesRequestItem(BaseModel):
    device_id: int
    metric: str
    label: str | None = None

class SeriesRequest(BaseModel):
    series: list[SeriesRequestItem]
    start: datetime | None = None
    end: datetime | None = None
    limit_per_series: int = 200

@router.post('/series')
def get_series(payload: SeriesRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if len(payload.series) > 20 or not 1 <= payload.limit_per_series <= 1000:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="Limites de séries invalides")
    for item in payload.series:
        require_device_access(db, user, item.device_id)
    out = []
    for item in payload.series[:20]:
        rows = measurement_service.list_measurements(db, device_id=item.device_id, metric=item.metric, start=payload.start, end=payload.end, limit=payload.limit_per_series, offset=0)
        rows = list(reversed(rows))
        out.append({
            'device_id': item.device_id,
            'metric': item.metric,
            'label': item.label or f"device {item.device_id} / {item.metric}",
            'unit': rows[-1].unit if rows else None,
            'points': [{'t': r.measured_at.isoformat(), 'v': r.value, 'unit': r.unit} for r in rows],
        })
    return {'series': out}
