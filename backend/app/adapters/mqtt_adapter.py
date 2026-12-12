# =============================================================================
# adapters/mqtt_adapter.py — Adaptateur MQTT
# -----------------------------------------------------------------------------
# Un message MQTT arrive sous forme d'octets (bytes). L'adaptateur :
#   1. transforme les octets en texte (décodage UTF-8) ;
#   2. lit le texte comme du JSON ;
#   3. vérifie que c'est bien un objet {...} ;
# puis renvoie un dictionnaire Python.
# En cas de problème, il lève ValueError (= "donnée invalide").
# =============================================================================

import json
from typing import Any


class MQTTAdapter:
    """Adapter for MQTT messages (bytes/str JSON payload)."""

    def parse_message(self, raw_message: Any, device_config: dict | None = None) -> dict:
        # 1) octets -> texte
        if isinstance(raw_message, (bytes, bytearray)):
            raw_message = raw_message.decode("utf-8")
        # 2) texte -> objet Python
        if isinstance(raw_message, str):
            try:
                data = json.loads(raw_message)
            except json.JSONDecodeError as e:
                raise ValueError(f"Payload MQTT JSON invalide: {e.msg}") from e
        elif isinstance(raw_message, dict):
            data = raw_message  # déjà un dictionnaire
        else:
            raise ValueError("Payload MQTT invalide")

        # 3) on refuse une liste [..], un nombre seul, etc.
        if not isinstance(data, dict):
            raise ValueError("Payload MQTT doit être un objet JSON")
        return data
