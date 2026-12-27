# =============================================================================
# routes/devices.py — API de gestion des appareils
# -----------------------------------------------------------------------------
#   GET    /api/v1/devices        liste (filtres ?protocol=MQTT&is_active=true)
#   POST   /api/v1/devices        création           -> 201
#   GET    /api/v1/devices/{id}   détail             -> 404 si inconnu
#   PUT    /api/v1/devices/{id}   modification
#   DELETE /api/v1/devices/{id}   suppression        -> 204 (pas de contenu)
# response_model : FastAPI convertit la réponse au format DeviceOut.
# Depends(get_db) : FastAPI fournit automatiquement une session de base.
#
# Après chaque création / modification / suppression, on demande au client MQTT
# de mettre ses abonnements à jour : un nouveau topic est écouté tout de suite,
# sans redémarrer le backend.
# =============================================================================

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.schemas.device import DeviceCreate, DeviceUpdate, DeviceOut
from backend.app.services import device_service
from backend.app.services.mqtt_manager import mqtt_manager

router = APIRouter(prefix="/devices", tags=["devices"])
logger = logging.getLogger(__name__)


def _sync_mqtt() -> None:
    """Met à jour les abonnements MQTT. Une erreur ici ne doit jamais faire
    échouer la requête HTTP (l'appareil est déjà enregistré en base)."""
    try:
        mqtt_manager.refresh_subscriptions()
    except Exception as e:
        logger.warning("Mise à jour des abonnements MQTT impossible: %s", e)


@router.get("", response_model=list[DeviceOut])
def list_devices(
    protocol: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return device_service.list_devices(db, protocol=protocol, is_active=is_active)


@router.post("", response_model=DeviceOut, status_code=201)
def create_device(payload: DeviceCreate, db: Session = Depends(get_db)):
    try:
        device = device_service.create_device(db, payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    _sync_mqtt()
    return device


@router.get("/{device_id}/metrics")
def get_device_metrics(device_id: int, db: Session = Depends(get_db)):
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")
    from sqlalchemy import select, func
    from backend.app.db.models import Measurement
    rows = db.execute(select(Measurement.metric, func.max(Measurement.unit)).where(Measurement.device_id==device_id).group_by(Measurement.metric).order_by(Measurement.metric)).all()
    return {"device_id": device_id, "metrics": [{"metric": r[0], "unit": r[1]} for r in rows]}

@router.get("/{device_id}", response_model=DeviceOut)
def get_device(device_id: int, db: Session = Depends(get_db)):
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")
    return device


@router.put("/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, payload: DeviceUpdate, db: Session = Depends(get_db)):
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")
    try:
        device = device_service.update_device(db, device, payload)
    except ValueError as e:
        # ex : passage en MQTT sans topic
        raise HTTPException(status_code=400, detail=str(e))
    _sync_mqtt()
    return device


@router.delete("/{device_id}", status_code=204)
def delete_device(device_id: int, db: Session = Depends(get_db)):
    device = device_service.get_device(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Appareil introuvable")
    device_service.delete_device(db, device)
    _sync_mqtt()
    return None
