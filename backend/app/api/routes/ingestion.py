from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.services import device_service, measurement_service
from backend.app.adapters.http_adapter import HTTPAdapter

router = APIRouter(prefix="/ingest", tags=["ingestion"])
http_adapter = HTTPAdapter()


@router.post("/http/{device_id}")
def ingest_http(device_id: int, payload: dict = Body(...), db: Session = Depends(get_db)):
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")
    try:
        parsed = http_adapter.parse_message(payload, {"device_id": device_id})
        created = measurement_service.ingest_measurements(db, device, parsed, protocol="HTTP")
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return {
        "status": "success",
        "device_id": device_id,
        "protocol": "HTTP",
        "accepted_measurements": len(created),
        "measurement_ids": [m.id for m in created],
    }
