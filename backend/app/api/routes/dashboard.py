from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select, func, desc

from backend.app.db.database import get_db
from backend.app.db.models import Device, Measurement, Alert

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    total_devices = db.scalar(select(func.count()).select_from(Device)) or 0
    active_devices = db.scalar(select(func.count()).select_from(Device).where(Device.is_active.is_(True))) or 0
    inactive_devices = total_devices - active_devices
    total_measurements = db.scalar(select(func.count()).select_from(Measurement)) or 0
    active_alerts = db.scalar(select(func.count()).select_from(Alert).where(Alert.status == "active")) or 0

    latest = list(db.scalars(select(Measurement).order_by(desc(Measurement.measured_at), desc(Measurement.id)).limit(10)).all())

    # simple aggregation: counts per protocol
    by_protocol_rows = db.execute(
        select(Measurement.protocol, func.count(Measurement.id)).group_by(Measurement.protocol)
    ).all()
    by_protocol = {proto: count for proto, count in by_protocol_rows}

    return {
        "total_devices": total_devices,
        "active_devices": active_devices,
        "inactive_devices": inactive_devices,
        "total_measurements": total_measurements,
        "active_alerts": active_alerts,
        "measurements_by_protocol": by_protocol,
        "latest_measurements": [
            {
                "id": m.id,
                "device_id": m.device_id,
                "metric": m.metric,
                "value": m.value,
                "unit": m.unit,
                "protocol": m.protocol,
                "measured_at": m.measured_at,
            }
            for m in latest
        ],
    }
