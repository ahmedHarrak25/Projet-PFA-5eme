from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.db.models import Device
from backend.app.schemas.device import DeviceCreate, DeviceUpdate


def list_devices(db: Session, protocol: str | None = None, is_active: bool | None = None) -> list[Device]:
    stmt = select(Device).order_by(Device.id.desc())
    if protocol:
        stmt = stmt.where(Device.protocol == protocol.upper())
    if is_active is not None:
        stmt = stmt.where(Device.is_active == is_active)
    return list(db.scalars(stmt).all())


def get_device(db: Session, device_id: int) -> Device | None:
    return db.get(Device, device_id)


def get_device_by_mqtt_topic(db: Session, topic: str) -> Device | None:
    stmt = select(Device).where(Device.mqtt_topic == topic)
    return db.scalars(stmt).first()


def get_device_by_coap_resource(db: Session, resource: str) -> Device | None:
    stmt = select(Device).where(Device.coap_resource == resource)
    return db.scalars(stmt).first()


def create_device(db: Session, payload: DeviceCreate) -> Device:
    data = payload.model_dump()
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
    db.commit()
    db.refresh(device)

    # fill id-based defaults
    changed = False
    if proto == "HTTP" and (not device.http_endpoint_hint or "{id}" in device.http_endpoint_hint):
        device.http_endpoint_hint = f"/api/v1/ingest/http/{device.id}"
        changed = True
    if proto == "COAP" and (not device.coap_resource or "{id}" in device.coap_resource):
        device.coap_resource = f"/iot/devices/{device.id}/telemetry"
        changed = True
    if changed:
        db.add(device)
        db.commit()
        db.refresh(device)

    return device


def update_device(db: Session, device: Device, payload: DeviceUpdate) -> Device:
    data = payload.model_dump(exclude_unset=True)
    if "protocol" in data and data["protocol"]:
        data["protocol"] = data["protocol"].upper()

    # merge for validation logic
    new_protocol = data.get("protocol", device.protocol)
    new_mqtt_topic = data.get("mqtt_topic", device.mqtt_topic)
    new_coap_resource = data.get("coap_resource", device.coap_resource)

    if new_protocol == "MQTT" and not new_mqtt_topic:
        raise ValueError("mqtt_topic est requis pour un appareil MQTT")
    if new_protocol == "HTTP" and not data.get("http_endpoint_hint", device.http_endpoint_hint):
        data["http_endpoint_hint"] = f"/api/v1/ingest/http/{device.id}"
    if new_protocol == "COAP" and not new_coap_resource:
        data["coap_resource"] = f"/iot/devices/{device.id}/telemetry"

    # clean irrelevant fields
    if new_protocol != "MQTT":
        data.setdefault("mqtt_topic", None)
    if new_protocol != "COAP":
        data.setdefault("coap_resource", None)

    for k, v in data.items():
        setattr(device, k, v)

    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def delete_device(db: Session, device: Device) -> None:
    db.delete(device)
    db.commit()
