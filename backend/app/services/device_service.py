# =============================================================================
# device_service.py — Gestion des appareils (CRUD)
# -----------------------------------------------------------------------------
# CRUD = Create (créer), Read (lire), Update (modifier), Delete (supprimer).
# Les routes de l'API (api/routes/devices.py) appellent ces fonctions ;
# MQTT et CoAP les utilisent aussi pour retrouver un appareil.
# =============================================================================

from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.db.models import Device
from backend.app.schemas.device import DeviceCreate, DeviceUpdate
from backend.app.services.mapping_service import validate_mapping_spec


def list_devices(db: Session, protocol: str | None = None, is_active: bool | None = None) -> list[Device]:
    """Liste les appareils (les plus récents d'abord), avec filtres facultatifs."""
    stmt = select(Device).order_by(Device.id.desc())
    if protocol:
        stmt = stmt.where(Device.protocol == protocol.upper())
    if is_active is not None:
        stmt = stmt.where(Device.is_active == is_active)
    return list(db.scalars(stmt).all())


def get_device(db: Session, device_id: int) -> Device | None:
    """Retourne l'appareil, ou None s'il n'existe pas."""
    return db.get(Device, device_id)


def get_device_by_mqtt_topic(db: Session, topic: str) -> Device | None:
    """Utilisée par MQTT : quel appareil MQTT est configuré avec ce topic ?
    On ne cherche que parmi les appareils MQTT : un ancien topic resté sur un
    appareil passé en HTTP ou CoAP ne doit pas "masquer" le vrai appareil MQTT."""
    stmt = select(Device).where(Device.mqtt_topic == topic, Device.protocol == "MQTT")
    return db.scalars(stmt).first()


def get_device_by_coap_resource(db: Session, resource: str) -> Device | None:
    """Utilisée par CoAP : quel appareil est configuré avec cette ressource ?"""
    stmt = select(Device).where(Device.coap_resource == resource)
    return db.scalars(stmt).first()


def create_device(db: Session, payload: DeviceCreate) -> Device:
    """Crée un appareil. Remplit automatiquement l'URL HTTP ou la ressource CoAP si
    elles sont vides (elles dépendent de l'id, connu seulement après l'enregistrement)."""
    data = payload.model_dump()  # schéma Pydantic -> dictionnaire
    proto = data["protocol"].upper()
    data["protocol"] = proto

    # sensible defaults
    if proto == "HTTP" and not data.get("http_endpoint_hint"):
        # placeholder; will be updated after id is known
        data["http_endpoint_hint"] = "/api/v1/ingest/http/{id}"
    if proto == "COAP" and not data.get("coap_resource"):
        data["coap_resource"] = "/iot/devices/{id}/telemetry"

    device = Device(**data)
    db.add(device)
    db.commit()       # 1er enregistrement : la base attribue un id
    db.refresh(device)

    # Remplace "{id}" par le vrai numéro maintenant qu'on le connaît
    changed = False
    if proto == "HTTP" and (not device.http_endpoint_hint or "{id}" in device.http_endpoint_hint):
        device.http_endpoint_hint = f"/api/v1/ingest/http/{device.id}"
        changed = True
    if proto == "COAP" and (not device.coap_resource or "{id}" in device.coap_resource):
        device.coap_resource = f"/iot/devices/{device.id}/telemetry"
        changed = True
    # MQTT : on peut saisir "iot/devices/{id}/telemetry" sans connaître l'id à l'avance
    if proto == "MQTT" and device.mqtt_topic and "{id}" in device.mqtt_topic:
        device.mqtt_topic = device.mqtt_topic.replace("{id}", str(device.id))
        changed = True
    if changed:
        db.add(device)
        db.commit()
        db.refresh(device)

    return device


def update_device(db: Session, device: Device, payload: DeviceUpdate) -> Device:
    """Modifie un appareil. Seuls les champs envoyés sont changés."""
    data = payload.model_dump(exclude_unset=True)  # exclude_unset : uniquement les champs envoyés
    if "protocol" in data and data["protocol"]:
        data["protocol"] = data["protocol"].upper()
    if "message_format" in data and data["message_format"]:
        data["message_format"] = str(data["message_format"]).lower().strip()

    # On calcule l'état "après modification" pour vérifier la cohérence
    new_protocol = data.get("protocol", device.protocol)
    new_mqtt_topic = data.get("mqtt_topic", device.mqtt_topic)
    new_coap_resource = data.get("coap_resource", device.coap_resource)

    if new_protocol == "MQTT" and not new_mqtt_topic:
        raise ValueError("mqtt_topic est requis pour un appareil MQTT")  # -> erreur 400
    if new_protocol == "HTTP" and not data.get("http_endpoint_hint", device.http_endpoint_hint):
        data["http_endpoint_hint"] = f"/api/v1/ingest/http/{device.id}"
    if new_protocol == "COAP" and not new_coap_resource:
        data["coap_resource"] = f"/iot/devices/{device.id}/telemetry"

    # Vide les champs des autres protocoles (seulement s'ils n'ont pas été envoyés)
    if new_protocol != "MQTT":
        data.setdefault("mqtt_topic", None)
    if new_protocol != "COAP":
        data.setdefault("coap_resource", None)

    # Validate merged mapping/format state.
    new_format = data.get("message_format", getattr(device, "message_format", "json") or "json")
    if "mapping_spec" in data:
        new_mapping = data.get("mapping_spec")
    else:
        new_mapping = getattr(device, "mapping_spec", None)
    # If format changed and mapping not provided, drop incompatible mapping unless it's valid.
    if "message_format" in data and "mapping_spec" not in data:
        try:
            validate_mapping_spec(new_format, new_mapping, allow_empty_json=True)
        except Exception:
            data["mapping_spec"] = None
            new_mapping = None
    data["mapping_spec"] = validate_mapping_spec(new_format, new_mapping, allow_empty_json=True)

    # Applique les modifications sur l'objet, puis enregistre
    for k, v in data.items():
        setattr(device, k, v)

    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def delete_device(db: Session, device: Device) -> None:
    """Supprime l'appareil (ses mesures, règles et alertes sont supprimées avec lui)."""
    from sqlalchemy import delete
    from backend.app.db.models import UserDeviceGrant
    db.execute(delete(UserDeviceGrant).where(UserDeviceGrant.device_id == device.id))
    db.delete(device)
    db.commit()
