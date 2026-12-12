# =============================================================================
# routes/ingestion.py — Réception des mesures en HTTP
# -----------------------------------------------------------------------------
# Un capteur HTTP envoie :  POST /api/v1/ingest/http/{device_id}
# avec un corps JSON, ex : {"temperature": 24.8, "humidity": 61}
# Codes de réponse : 200 OK | 404 appareil inconnu |
#                    400 mauvais protocole ou appareil désactivé | 422 données invalides
# =============================================================================

from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.services import device_service, measurement_service
from backend.app.adapters.http_adapter import HTTPAdapter

# Un "router" regroupe des routes ; il est branché dans main.py
router = APIRouter(prefix="/ingest", tags=["ingestion"])
http_adapter = HTTPAdapter()


@router.post("/http/{device_id}")
def ingest_http(device_id: int, payload: dict = Body(...), db: Session = Depends(get_db)):
    # 1) L'appareil existe-t-il ? (l'id vient de l'URL)
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")
    try:
        # 2) Adaptateur HTTP, puis 3) service commun aux 3 protocoles
        parsed = http_adapter.parse_message(payload, {"device_id": device_id})
        created = measurement_service.ingest_measurements(db, device, parsed, protocol="HTTP")
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # 4) Réponse : combien de mesures ont été acceptées
    return {
        "status": "success",
        "device_id": device_id,
        "protocol": "HTTP",
        "accepted_measurements": len(created),
        "measurement_ids": [m.id for m in created],
    }
