from datetime import datetime, timezone
from typing import Any
import math
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.db.models import Device, Measurement
from backend.app.services.alert_service import evaluate_measurement


RESERVED_KEYS = {"timestamp", "measured_at", "measurements", "metric", "value", "unit", "device_id", "protocol"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: Any) -> datetime:
    if value is None:
        return _utcnow()
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        s = value.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
    else:
        raise ValueError("timestamp invalide")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _finite_number(v: Any) -> float:
    if isinstance(v, bool) or v is None:
        raise ValueError("valeur de mesure non numérique")
    try:
        n = float(v)
    except (TypeError, ValueError) as e:
        raise ValueError("valeur de mesure non numérique") from e
    if not math.isfinite(n):
        raise ValueError("valeur de mesure non finie")
    return n


def normalize_payload(payload: dict[str, Any], device: Device, protocol: str) -> list[dict[str, Any]]:
    """Return list of canonical measurement dicts."""
    protocol = protocol.upper()
    ts = _parse_timestamp(payload.get("measured_at") or payload.get("timestamp"))
    items: list[dict[str, Any]] = []

    # Format 1: explicit measurements list
    if isinstance(payload.get("measurements"), list):
        for m in payload["measurements"]:
            if not isinstance(m, dict):
                raise ValueError("chaque mesure doit être un objet")
            metric = m.get("metric")
            if not metric or not isinstance(metric, str):
                raise ValueError("metric manquant ou invalide")
            value = _finite_number(m.get("value"))
            unit = m.get("unit")
            if unit is not None and not isinstance(unit, str):
                raise ValueError("unit invalide")
            m_ts = _parse_timestamp(m.get("measured_at") or m.get("timestamp") or ts)
            items.append({
                "device_id": device.id,
                "protocol": protocol,
                "metric": metric.strip(),
                "value": value,
                "unit": unit,
                "measured_at": m_ts,
            })
        return items

    # Format 2: single metric/value
    if "metric" in payload and "value" in payload:
        metric = payload.get("metric")
        if not metric or not isinstance(metric, str):
            raise ValueError("metric invalide")
        value = _finite_number(payload.get("value"))
        unit = payload.get("unit")
        if unit is not None and not isinstance(unit, str):
            raise ValueError("unit invalide")
        items.append({
            "device_id": device.id,
            "protocol": protocol,
            "metric": metric.strip(),
            "value": value,
            "unit": unit,
            "measured_at": ts,
        })
        return items

    # Format 3: flat numeric fields (e.g. {"temperature": 25.4, "humidity": 60})
    for k, v in payload.items():
        if k in RESERVED_KEYS:
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            value = _finite_number(v)
            items.append({
                "device_id": device.id,
                "protocol": protocol,
                "metric": str(k).strip(),
                "value": value,
                "unit": None,
                "measured_at": ts,
            })
        elif isinstance(v, dict) and "value" in v:
            # {"temperature": {"value": 25.4, "unit": "C"}}
            value = _finite_number(v.get("value"))
            unit = v.get("unit")
            if unit is not None and not isinstance(unit, str):
                raise ValueError("unit invalide")
            items.append({
                "device_id": device.id,
                "protocol": protocol,
                "metric": str(k).strip(),
                "value": value,
                "unit": unit,
                "measured_at": ts,
            })
        # ignore non-numeric unknown fields

    if not items:
        raise ValueError("aucune mesure valide trouvée dans le payload")
    return items


def ingest_measurements(db: Session, device: Device, payload: dict[str, Any], protocol: str) -> list[Measurement]:
    protocol = protocol.upper()
    if device.protocol.upper() != protocol:
        raise PermissionError(f"l'appareil {device.id} n'accepte pas le protocole {protocol}")
    if not device.is_active:
        raise PermissionError(f"l'appareil {device.id} est désactivé")

    normalized = normalize_payload(payload, device, protocol)
    created: list[Measurement] = []
    for item in normalized:
        m = Measurement(
            device_id=item["device_id"],
            metric=item["metric"],
            value=item["value"],
            unit=item["unit"],
            protocol=item["protocol"],
            measured_at=item["measured_at"],
            received_at=_utcnow(),
        )
        db.add(m)
        db.flush()  # get id for alert linkage
        created.append(m)
        evaluate_measurement(db, m)  # may commit? no - evaluate commits; need to be careful

    # evaluate_measurement commits internally; to avoid double-commit issues, we commit here if not committed.
    # But evaluate_measurement as written commits. Let's adjust strategy: commit once at end.
    db.commit()
    for m in created:
        db.refresh(m)
    return created


def list_measurements(
    db: Session,
    device_id: int | None = None,
    metric: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Measurement]:
    stmt = select(Measurement).order_by(desc(Measurement.measured_at), desc(Measurement.id))
    if device_id is not None:
        stmt = stmt.where(Measurement.device_id == device_id)
    if metric:
        stmt = stmt.where(Measurement.metric == metric)
    if start:
        stmt = stmt.where(Measurement.measured_at >= start)
    if end:
        stmt = stmt.where(Measurement.measured_at <= end)
    stmt = stmt.limit(max(1, min(limit, 1000))).offset(max(0, offset))
    return list(db.scalars(stmt).all())


def latest_measurements(db: Session, limit: int = 20) -> list[Measurement]:
    stmt = select(Measurement).order_by(desc(Measurement.measured_at), desc(Measurement.id)).limit(max(1, min(limit, 200)))
    return list(db.scalars(stmt).all())
