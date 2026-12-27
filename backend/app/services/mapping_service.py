from __future__ import annotations

from typing import Any


class MappingValidationError(ValueError):
    pass


SUPPORTED_FORMATS = {"json", "binary", "csv", "key_value"}
SUPPORTED_BINARY_TYPES = {"uint8", "int8", "uint16", "int16", "uint32", "int32", "float32", "float64"}
SUPPORTED_BYTE_ORDERS = {"big", "little"}
SUPPORTED_TS_ENCODINGS = {"iso8601", "unix_seconds", "unix_ms"}


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise MappingValidationError(msg)


def _is_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate_mapping_spec(message_format: str, mapping_spec: dict | None, *, allow_empty_json: bool = True) -> dict | None:
    """Validate mapping_spec for a device format. Returns normalized spec or None."""
    fmt = (message_format or "json").lower().strip()
    _require(fmt in SUPPORTED_FORMATS, f"message_format invalide: {fmt}")

    if mapping_spec is None:
        if fmt == "json" and allow_empty_json:
            return None
        raise MappingValidationError("mapping_spec requis pour ce format")

    _require(isinstance(mapping_spec, dict), "mapping_spec doit être un objet JSON")
    spec = dict(mapping_spec)
    version = spec.get("version", 1)
    _require(version == 1, "mapping_spec.version doit valoir 1")
    mode = spec.get("mode", "single")
    _require(mode in {"single", "rows"}, "mapping_spec.mode doit valoir 'single' ou 'rows'")

    fields = spec.get("fields", {})
    _require(isinstance(fields, dict), "mapping_spec.fields doit être un objet")
    spec["fields"] = fields
    constants = spec.get("constants", {})
    _require(isinstance(constants, dict), "mapping_spec.constants doit être un objet")
    spec["constants"] = constants

    # required extraction targets
    has_metric = _is_str(fields.get("metric")) or _is_str(constants.get("metric"))
    has_value = _is_str(fields.get("value")) or "value" in constants
    _require(has_metric, "mapping_spec doit définir metric (fields.metric ou constants.metric)")
    _require(has_value, "mapping_spec doit définir value (fields.value ou constants.value)")

    ts_enc = spec.get("timestamp_encoding", "iso8601")
    _require(ts_enc in SUPPORTED_TS_ENCODINGS, "timestamp_encoding invalide")
    spec["timestamp_encoding"] = ts_enc

    if fmt == "json":
        _validate_json_spec(spec)
    elif fmt == "binary":
        _validate_binary_spec(spec)
    elif fmt == "csv":
        _validate_csv_spec(spec)
    elif fmt == "key_value":
        _validate_kv_spec(spec)

    return spec


def _validate_json_spec(spec: dict) -> None:
    if spec.get("mode") == "rows":
        _require(_is_str(spec.get("rows_path")), "rows_path requis en mode rows (JSON)")
    # fields are JSON Pointer-like paths or relative paths; basic check only
    for k, v in spec.get("fields", {}).items():
        if v is None or v == "":
            continue
        _require(isinstance(v, str), f"fields.{k} doit être une chaîne")


def _validate_binary_spec(spec: dict) -> None:
    b = spec.get("binary")
    _require(isinstance(b, dict), "mapping_spec.binary requis pour format binary")
    byte_order = b.get("byte_order", "big")
    _require(byte_order in SUPPORTED_BYTE_ORDERS, "binary.byte_order invalide")
    b["byte_order"] = byte_order
    length = b.get("length")
    _require(isinstance(length, int) and length > 0, "binary.length doit être un entier > 0")
    fields = b.get("fields")
    _require(isinstance(fields, list) and fields, "binary.fields doit être une liste non vide")
    seen = set()
    for item in fields:
        _require(isinstance(item, dict), "chaque binary.fields[] doit être un objet")
        name = item.get("name")
        _require(_is_str(name), "binary.fields[].name requis")
        _require(name not in seen, f"binary.fields nom dupliqué: {name}")
        seen.add(name)
        ftype = item.get("type")
        _require(ftype in SUPPORTED_BINARY_TYPES, f"type binaire invalide: {ftype}")
        offset = item.get("offset")
        _require(isinstance(offset, int) and offset >= 0, f"offset invalide pour {name}")
        if "scale" in item and item["scale"] is not None:
            _require(isinstance(item["scale"], (int, float)) and not isinstance(item["scale"], bool), f"scale invalide pour {name}")
    # ensure referenced fields exist
    available = set(seen)
    for key in ("value", "timestamp", "metric", "unit"):
        ref = spec.get("fields", {}).get(key)
        if isinstance(ref, str) and ref and ref not in spec.get("constants", {}):
            # allow JSON-like path not used in binary; in binary we expect field names
            _require(ref in available or ref.startswith("/"), f"fields.{key} référence un champ binaire inconnu: {ref}")


def _validate_csv_spec(spec: dict) -> None:
    c = spec.get("csv", {})
    _require(isinstance(c, dict), "mapping_spec.csv doit être un objet")
    delim = c.get("delimiter", ",")
    _require(isinstance(delim, str) and len(delim) == 1, "csv.delimiter doit être un caractère")
    c.setdefault("delimiter", ",")
    c.setdefault("has_header", True)
    spec["csv"] = c
    if spec.get("mode") == "rows":
        # rows mode natural for CSV; no rows_path needed
        pass


def _validate_kv_spec(spec: dict) -> None:
    kv = spec.get("key_value", {})
    _require(isinstance(kv, dict), "mapping_spec.key_value doit être un objet")
    kv.setdefault("pair_separator", "&")
    kv.setdefault("kv_separator", "=")
    _require(isinstance(kv["pair_separator"], str) and kv["pair_separator"], "key_value.pair_separator invalide")
    _require(isinstance(kv["kv_separator"], str) and kv["kv_separator"], "key_value.kv_separator invalide")
    spec["key_value"] = kv


def get_by_json_pointer(data: Any, pointer: str) -> Any:
    """Resolve a minimal JSON Pointer (/a/b/0). Returns None if missing."""
    if pointer == "" or pointer == "/":
        return data
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        # not a pointer; treat as literal key for flat objects
        if isinstance(data, dict):
            return data.get(pointer)
        return None
    parts = pointer.lstrip("/").split("/")
    cur = data
    for raw in parts:
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, list):
            try:
                idx = int(part)
            except ValueError:
                return None
            if idx < 0 or idx >= len(cur):
                return None
            cur = cur[idx]
        elif isinstance(cur, dict):
            if part not in cur:
                return None
            cur = cur[part]
        else:
            return None
    return cur
