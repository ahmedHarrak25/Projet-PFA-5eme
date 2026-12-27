from __future__ import annotations

import base64
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.schemas.message_mapping import MessagePreviewRequest, MessagePreviewResponse
from backend.app.services import device_service
from backend.app.services.mapping_service import MappingValidationError, validate_mapping_spec
from backend.app.services.message_decoder import DecodeError, decode_message
from backend.app.services.measurement_service import normalize_decoded_records, normalize_payload
from backend.app.db.models import Device

router = APIRouter(tags=["ingestion"])


def _coerce_sample(fmt: str, sample: Any) -> Any:
    if fmt == "binary":
        if isinstance(sample, str):
            s = sample.strip()
            # accept hex string (with spaces or 0x prefixes)
            s_clean = s.replace("0x", "").replace(" ", "").replace("\n", "").replace("\r", "").replace("\t", "")
            if not s_clean:
                return b""
            try:
                return bytes.fromhex(s_clean)
            except ValueError:
                # try base64
                try:
                    return base64.b64decode(s, validate=False)
                except Exception as e:
                    raise DecodeError("Echantillon binaire invalide (hex ou base64 attendu)") from e
        if isinstance(sample, list):
            try:
                return bytes(int(x) & 0xFF for x in sample)
            except Exception as e:
                raise DecodeError("Liste d'octets invalide") from e
    return sample


@router.post("/message-preview", response_model=MessagePreviewResponse)
def preview_message(payload: MessagePreviewRequest, db: Session = Depends(get_db)):
    fmt = (payload.message_format or "json").lower().strip()
    mapping_spec = payload.mapping_spec
    errors: list[dict[str, Any]] = []

    device = None
    if payload.device_id is not None:
        device = device_service.get_device(db, payload.device_id)
        if not device:
            return MessagePreviewResponse(ok=False, message_format=fmt, errors=[{"field": "device_id", "message": "Appareil introuvable"}])
        if payload.message_format == "json" and payload.mapping_spec is None:
            # default to device settings when user previews existing device
            fmt = getattr(device, "message_format", fmt) or fmt
            mapping_spec = getattr(device, "mapping_spec", None)
        elif payload.mapping_spec is None:
            mapping_spec = getattr(device, "mapping_spec", None)
            fmt = payload.message_format or getattr(device, "message_format", fmt) or fmt

    try:
        mapping_spec = validate_mapping_spec(fmt, mapping_spec, allow_empty_json=True)
    except MappingValidationError as e:
        return MessagePreviewResponse(ok=False, message_format=fmt, errors=[{"field": "mapping_spec", "message": str(e)}])

    try:
        sample = _coerce_sample(fmt, payload.sample)
        records, meta = decode_message(fmt, sample, mapping_spec)
        # normalize legacy marker for display
        out_records = []
        dummy = device or Device(id=payload.device_id or 0, protocol=(payload.protocol or "HTTP").upper())
        for rec in records:
            if rec.get("__legacy_json__"):
                # validate legacy payload shape
                normalized = normalize_payload(rec.get("payload"), dummy, dummy.protocol)
                out_records.append({"legacy_json": True, "payload": rec.get("payload"), "normalized_count": len(normalized)})
            else:
                out_records.append(rec)
        if out_records and not any("legacy_json" in r for r in out_records):
            normalize_decoded_records(out_records, dummy, dummy.protocol)
        return MessagePreviewResponse(ok=True, message_format=fmt, records=out_records, meta=meta)
    except (DecodeError, ValueError) as e:
        errors.append({"field": "sample", "message": str(e)})
        return MessagePreviewResponse(ok=False, message_format=fmt, errors=errors, meta={})
