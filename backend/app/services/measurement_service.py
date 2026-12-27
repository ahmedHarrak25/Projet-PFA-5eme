# =============================================================================
# measurement_service.py — LE CŒUR DE LA PLATEFORME
# -----------------------------------------------------------------------------
# Toutes les mesures passent par ici, qu'elles viennent de MQTT, HTTP ou CoAP.
# Ce service :
#   1. NORMALISE : transforme les différents formats JSON reçus en une liste
#      de mesures ayant toutes la même forme (le "modèle canonique") :
#        {device_id, protocol, metric, value, unit, measured_at}
#   2. VALIDE : refuse les valeurs qui ne sont pas des nombres, les dates
#      invalides, les appareils désactivés...
#   3. ENREGISTRE les mesures dans la table `measurements`.
#   4. Lance l'ÉVALUATION DES ALERTES pour chaque mesure.
#
# Comme les 3 protocoles utilisent ce même code, le stockage, les alertes et
# l'affichage fonctionnent pareil pour tous : c'est la "généricité".
# =============================================================================

from datetime import datetime, timezone
from typing import Any
import math
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.db.models import Device, Measurement
from backend.app.services.alert_service import evaluate_measurement
from backend.app.services.message_decoder import decode_message, DecodeError


# Clés qui ont un rôle spécial : elles ne sont jamais prises pour un nom de mesure.
# Ex : dans {"temperature": 25, "timestamp": "..."}, "timestamp" n'est pas une mesure.
RESERVED_KEYS = {"timestamp", "measured_at", "measurements", "metric", "value", "unit", "device_id", "protocol"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: Any) -> datetime:
    """Lit une date au format ISO 8601 (ex : "2026-12-09T14:30:00Z") et la convertit en UTC.
    Si aucune date n'est fournie, on prend l'heure actuelle."""
    if value is None:
        return _utcnow()
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        s = value.strip()
        # Le "Z" final signifie UTC ; Python préfère l'écriture "+00:00"
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)  # lève ValueError si la date est mal écrite
    else:
        raise ValueError("timestamp invalide")
    if dt.tzinfo is None:
        # date sans fuseau horaire : on considère qu'elle est déjà en UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _finite_number(v: Any) -> float:
    """Vérifie qu'une valeur est un vrai nombre "fini".
    Refuse : True/False, None, du texte, NaN ("pas un nombre") et l'infini."""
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
    """Transforme le JSON reçu en liste de mesures "canoniques" (même forme pour tous).

    3 formats d'entrée sont acceptés :
      Format 1 (liste)  : {"measurements": [{"metric": "temperature", "value": 25.4, "unit": "C"}]}
      Format 2 (unique) : {"metric": "temperature", "value": 25.4, "unit": "C"}
      Format 3 (plat)   : {"temperature": 25.4, "humidity": 60}   <- utilisé par les simulateurs
    Return list of canonical measurement dicts.
    """
    protocol = protocol.upper()
    # Date commune à toutes les mesures du message (ou maintenant si absente)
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
            # chaque mesure de la liste peut avoir sa propre date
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
    # Chaque clé dont la valeur est un nombre devient une mesure.
    # C'est ce qui permet d'accepter N'IMPORTE QUELLE métrique sans changer le code.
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
        # les champs non numériques inconnus sont ignorés (ex : "status": "ok")

    if not items:
        raise ValueError("aucune mesure valide trouvée dans le payload")
    return items


def normalize_decoded_records(records: list[dict[str, Any]], device: Device, protocol: str) -> list[dict[str, Any]]:
    """Validate decoded/mapped records into canonical measurement dicts."""
    protocol = protocol.upper()
    items: list[dict[str, Any]] = []
    for rec in records:
        if not isinstance(rec, dict):
            raise ValueError("Enregistrement décodé invalide")
        metric = rec.get("metric")
        if not metric or not isinstance(metric, str):
            raise ValueError("metric manquant ou invalide")
        value = _finite_number(rec.get("value"))
        unit = rec.get("unit")
        if unit is not None and not isinstance(unit, str):
            raise ValueError("unit invalide")
        measured_at = _parse_timestamp(rec.get("timestamp") if rec.get("timestamp") is not None else rec.get("measured_at"))
        metadata = rec.get("metadata")
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata invalide")
        items.append({
            "device_id": device.id,
            "protocol": protocol,
            "metric": metric.strip(),
            "value": value,
            "unit": unit,
            "measured_at": measured_at,
            "metadata_json": metadata,
        })
    if not items:
        raise ValueError("aucune mesure valide trouvée dans le payload")
    return items


def ingest_decoded_records(db: Session, device: Device, records: list[dict[str, Any]], protocol: str) -> list[Measurement]:
    protocol = protocol.upper()
    if device.protocol.upper() != protocol:
        raise PermissionError(f"l'appareil {device.id} n'accepte pas le protocole {protocol}")
    if not device.is_active:
        raise PermissionError(f"l'appareil {device.id} est désactivé")

    normalized = normalize_decoded_records(records, device, protocol)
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
            metadata_json=item.get("metadata_json"),
        )
        db.add(m)
        db.flush()
        created.append(m)
        evaluate_measurement(db, m)

    db.commit()
    for m in created:
        db.refresh(m)
    return created


def ingest_raw_message(db: Session, device: Device, raw: Any, protocol: str, *, declared_device_id: Any = None) -> list[Measurement]:
    """Decode raw message using device format/mapping then ingest."""
    protocol = protocol.upper()
    if device.protocol.upper() != protocol:
        raise PermissionError(f"l'appareil {device.id} n'accepte pas le protocole {protocol}")
    if not device.is_active:
        raise PermissionError(f"l'appareil {device.id} est désactivé")

    message_format = getattr(device, "message_format", None) or "json"
    mapping_spec = getattr(device, "mapping_spec", None)

    try:
        records, _meta = decode_message(message_format, raw, mapping_spec)
    except DecodeError as e:
        raise ValueError(str(e)) from e

    # Legacy JSON path: keep existing normalization behavior exactly.
    if len(records) == 1 and records[0].get("__legacy_json__"):
        payload = records[0]["payload"]
        return ingest_measurements(db, device, payload, protocol)

    # Declared device id check (from mapping/metadata or explicit arg)
    for rec in records:
        md = rec.get("metadata") or {}
        declared = declared_device_id if declared_device_id is not None else md.get("declared_device_id")
        if declared is not None and str(declared) != str(device.id):
            raise ValueError(f"device_id déclaré ({declared}) ne correspond pas à l'appareil résolu ({device.id})")

    return ingest_decoded_records(db, device, records, protocol)


def ingest_measurements(db: Session, device: Device, payload: dict[str, Any], protocol: str) -> list[Measurement]:
    """Point d'entrée unique appelé par les 3 protocoles.

    Erreurs possibles (traduites en code de réponse par l'appelant) :
      PermissionError -> l'appareil n'a pas le droit d'envoyer (mauvais protocole ou désactivé)
      ValueError      -> les données sont invalides
    """
    protocol = protocol.upper()
    # Un appareil HTTP ne peut pas envoyer en MQTT, etc.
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
        # flush : envoie la mesure à la base pour obtenir son id (sans valider définitivement),
        # car l'alerte éventuelle doit pointer vers cette mesure.
        db.flush()
        created.append(m)
        # Vérifie les règles d'alerte pour cette mesure (cette fonction ne fait pas de commit)
        evaluate_measurement(db, m)

    # Un seul commit à la fin : soit tout est enregistré (mesures + alertes), soit rien.
    db.commit()
    for m in created:
        db.refresh(m)  # recharge les objets depuis la base (ids, dates...)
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
    """Recherche de mesures avec filtres facultatifs (appareil, métrique, période).
    Les plus récentes d'abord. limit/offset servent à la pagination (max 1000).
    start/end peuvent avoir n'importe quel fuseau (ex : +01:00) : la colonne
    convertit en UTC avant de comparer (voir DateTime dans db/models.py)."""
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
    """Les dernières mesures reçues, tous appareils confondus (max 200)."""
    stmt = select(Measurement).order_by(desc(Measurement.measured_at), desc(Measurement.id)).limit(max(1, min(limit, 200)))
    return list(db.scalars(stmt).all())
