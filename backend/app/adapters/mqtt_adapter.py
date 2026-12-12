import json
from typing import Any


class MQTTAdapter:
    """Adapter for MQTT messages (bytes/str JSON payload)."""

    def parse_message(self, raw_message: Any, device_config: dict | None = None) -> dict:
        if isinstance(raw_message, (bytes, bytearray)):
            raw_message = raw_message.decode("utf-8")
        if isinstance(raw_message, str):
            try:
                data = json.loads(raw_message)
            except json.JSONDecodeError as e:
                raise ValueError(f"Payload MQTT JSON invalide: {e.msg}") from e
        elif isinstance(raw_message, dict):
            data = raw_message
        else:
            raise ValueError("Payload MQTT invalide")

        if not isinstance(data, dict):
            raise ValueError("Payload MQTT doit être un objet JSON")
        return data
