from __future__ import annotations

import csv
import io
import json
import struct
from datetime import datetime, timezone
from typing import Any

from backend.app.services.mapping_service import get_by_json_pointer, validate_mapping_spec


class DecodeError(ValueError):
    pass


def _as_bytes(raw: Any) -> bytes:
    if isinstance(raw, (bytes, bytearray)):
        return bytes(raw)
    if isinstance(raw, str):
        return raw.encode("utf-8")
    if isinstance(raw, dict):
        return json.dumps(raw, ensure_ascii=False).encode("utf-8")
    raise DecodeError("Payload brut non supporté")


def _as_text(raw: Any) -> str:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, (bytes, bytearray)):
        return bytes(raw).decode("utf-8")
    if isinstance(raw, dict):
        return json.dumps(raw, ensure_ascii=False)
    raise DecodeError("Payload texte non supporté")


def _parse_json(raw: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    text = _as_text(raw)
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise DecodeError(f"JSON invalide: {e.msg}") from e


def _parse_timestamp_value(value: Any, encoding: str) -> Any:
    if value is None or value == "":
        return None
    if encoding == "iso8601":
        return value
    if encoding == "unix_seconds":
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise DecodeError("timestamp unix_seconds invalide")
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if encoding == "unix_ms":
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise DecodeError("timestamp unix_ms invalide")
        return datetime.fromtimestamp(float(value) / 1000.0, tz=timezone.utc)
    return value


def _extract_from_object(obj: Any, spec: dict) -> dict[str, Any]:
    fields = spec.get("fields", {})
    constants = spec.get("constants", {})
    out: dict[str, Any] = {}

    def pick(name: str) -> Any:
        if name in constants and constants[name] not in (None, ""):
            return constants[name]
        ref = fields.get(name)
        if not ref:
            return None
        if isinstance(obj, dict) and not str(ref).startswith("/") and ref in obj:
            # flat key convenience
            return obj.get(ref)
        return get_by_json_pointer(obj, ref)

    out["metric"] = pick("metric")
    out["value"] = pick("value")
    out["unit"] = pick("unit")
    out["timestamp"] = _parse_timestamp_value(pick("timestamp"), spec.get("timestamp_encoding", "iso8601"))
    # optional metadata
    metadata: dict[str, Any] = {}
    meta_spec = spec.get("metadata_fields", {})
    if isinstance(meta_spec, dict):
        for k, ref in meta_spec.items():
            if isinstance(ref, str) and ref:
                metadata[k] = get_by_json_pointer(obj, ref) if str(ref).startswith("/") else (obj.get(ref) if isinstance(obj, dict) else None)
    device_id_ref = spec.get("device_id_field")
    if isinstance(device_id_ref, str) and device_id_ref:
        declared = get_by_json_pointer(obj, device_id_ref) if device_id_ref.startswith("/") else (obj.get(device_id_ref) if isinstance(obj, dict) else None)
        if declared is not None:
            metadata["declared_device_id"] = declared
    out["metadata"] = metadata or None
    return out


def decode_json(raw: Any, spec: dict | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    data = _parse_json(raw)
    if spec is None:
        # legacy mode: return payload as-is marker
        if not isinstance(data, dict):
            raise DecodeError("Payload JSON legacy doit être un objet")
        return ([{"__legacy_json__": True, "payload": data}]), {"mode": "legacy_json"}

    mode = spec.get("mode", "single")
    if mode == "single":
        if not isinstance(data, dict):
            raise DecodeError("Payload JSON doit être un objet pour mode single")
        return ([_extract_from_object(data, spec)]), {"mode": "single"}

    # rows mode
    rows_path = spec.get("rows_path")
    rows = get_by_json_pointer(data, rows_path) if rows_path else data
    if not isinstance(rows, list):
        raise DecodeError("rows_path doit pointer vers une liste")
    common_ts = None
    ts_path = spec.get("timestamp_path")
    if isinstance(ts_path, str) and ts_path:
        common_ts = _parse_timestamp_value(get_by_json_pointer(data, ts_path), spec.get("timestamp_encoding", "iso8601"))
    out = []
    for row in rows:
        if not isinstance(row, dict):
            raise DecodeError("Chaque ligne doit être un objet")
        rec = _extract_from_object(row, spec)
        if rec.get("timestamp") is None and common_ts is not None:
            rec["timestamp"] = common_ts
        out.append(rec)
    return out, {"mode": "rows", "rows": len(out)}


def _binary_struct_type(ftype: str) -> str:
    return {
        "uint8": "B",
        "int8": "b",
        "uint16": "H",
        "int16": "h",
        "uint32": "I",
        "int32": "i",
        "float32": "f",
        "float64": "d",
    }[ftype]


def decode_binary(raw: Any, spec: dict) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    data = _as_bytes(raw)
    bspec = spec["binary"]
    expected_len = bspec["length"]
    if len(data) != expected_len:
        raise DecodeError(f"Taille binaire invalide: {len(data)} octets (attendu {expected_len})")
    endian = ">" if bspec.get("byte_order", "big") == "big" else "<"
    values: dict[str, Any] = {}
    for field in bspec["fields"]:
        name = field["name"]
        ftype = field["type"]
        offset = field["offset"]
        fmt = endian + _binary_struct_type(ftype)
        size = struct.calcsize(fmt)
        if offset + size > len(data):
            raise DecodeError(f"Champ binaire hors limites: {name}")
        val = struct.unpack(fmt, data[offset: offset + size])[0]
        if "scale" in field and field["scale"] is not None:
            # Arrondi à 12 chiffres significatifs : évite le bruit des flottants
            # (ex. 23 * 0.1 = 2.3000000000000003 -> 2.3) sans perte de précision utile.
            val = float(f"{float(val) * float(field['scale']):.12g}")
        values[name] = val

    # map to canonical using fields/constants
    out = _extract_from_object(values, spec)
    return [out], {"mode": "binary", "length": expected_len}


def decode_csv(raw: Any, spec: dict) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    text = _as_text(raw)
    csv_spec = spec.get("csv", {})
    delimiter = csv_spec.get("delimiter", ",")
    has_header = csv_spec.get("has_header", True)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise DecodeError("CSV vide")
    reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delimiter) if has_header else None
    rows: list[dict[str, Any]] = []
    if has_header:
        assert reader is not None
        for row in reader:
            rows.append(dict(row))
    else:
        # no header: use index-based columns
        plain = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
        for row in plain:
            rows.append({str(i): v for i, v in enumerate(row)})

    mode = spec.get("mode", "single")
    if mode == "single":
        if len(rows) != 1:
            # accept first row but be explicit? better require single
            rows = rows[:1]
        return [_extract_from_object(rows[0], spec)], {"mode": "single"}

    out = []
    for row in rows:
        out.append(_extract_from_object(row, spec))
    return out, {"mode": "rows", "rows": len(out)}


def decode_key_value(raw: Any, spec: dict) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    text = _as_text(raw).strip()
    kv = spec.get("key_value", {})
    pair_sep = kv.get("pair_separator", "&")
    kv_sep = kv.get("kv_separator", "=")
    obj: dict[str, Any] = {}
    if not text:
        raise DecodeError("Payload key_value vide")
    for part in text.split(pair_sep):
        if not part:
            continue
        if kv_sep not in part:
            raise DecodeError(f"Paire key_value invalide: {part}")
        k, v = part.split(kv_sep, 1)
        obj[k.strip()] = v.strip()
    return [_extract_from_object(obj, spec)], {"mode": "single"}


def decode_message(message_format: str, raw: Any, mapping_spec: dict | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    fmt = (message_format or "json").lower().strip()
    spec = validate_mapping_spec(fmt, mapping_spec, allow_empty_json=True)
    if fmt == "json":
        return decode_json(raw, spec)
    if fmt == "binary":
        if spec is None:
            raise DecodeError("mapping_spec requis pour binary")
        return decode_binary(raw, spec)
    if fmt == "csv":
        if spec is None:
            raise DecodeError("mapping_spec requis pour csv")
        return decode_csv(raw, spec)
    if fmt == "key_value":
        if spec is None:
            raise DecodeError("mapping_spec requis pour key_value")
        return decode_key_value(raw, spec)
    raise DecodeError(f"Format non supporté: {fmt}")
