# =============================================================================
# routes/ingestion.py — Réception des mesures en HTTP
# -----------------------------------------------------------------------------
# POST /api/v1/ingest/http/{device_id}
# - JSON legacy (objet) conservé
# - corps brut (binaire/CSV/key_value/JSON) décodé selon device.message_format
# =============================================================================

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.services import device_service, measurement_service

router = APIRouter(prefix="/ingest", tags=["ingestion"])


@router.post("/http/{device_id}")
async def ingest_http(device_id: int, request: Request, db: Session = Depends(get_db)):
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")

    raw = await request.body()
    content_type = (request.headers.get("content-type") or "").lower()

    # Preserve legacy JSON object behavior when body is JSON.
    payload: object = raw
    if "application/json" in content_type or (raw[:1] in (b"{", b"[")):
        try:
            payload = await request.json()
        except Exception:
            # fall back to raw bytes; decoder will report invalid JSON
            payload = raw

    try:
        created = measurement_service.ingest_raw_message(db, device, payload, protocol="HTTP")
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
