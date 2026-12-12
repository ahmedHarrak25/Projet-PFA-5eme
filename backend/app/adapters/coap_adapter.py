# =============================================================================
# adapters/coap_adapter.py — Adaptateur CoAP
# -----------------------------------------------------------------------------
# Comme pour MQTT, le contenu d'une requête CoAP arrive en octets (bytes).
# L'adaptateur les transforme en texte, puis en dictionnaire Python (JSON).
# En cas de problème, il lève ValueError (le serveur CoAP répond alors 4.00).
# =============================================================================

import json
from typing import Any


class CoAPAdapter:
    """Adapter for CoAP request payloads (bytes/str JSON)."""

    def parse_message(self, raw_message: Any, device_config: dict | None = None) -> dict:
        # octets -> texte
        if isinstance(raw_message, (bytes, bytearray)):
            raw_message = raw_message.decode("utf-8")
        # texte -> objet Python
        if isinstance(raw_message, str):
            try:
                data = json.loads(raw_message)
            except json.JSONDecodeError as e:
                raise ValueError(f"Payload CoAP JSON invalide: {e.msg}") from e
        elif isinstance(raw_message, dict):
            data = raw_message
        else:
            raise ValueError("Payload CoAP invalide")

        # on n'accepte qu'un objet JSON {...}
        if not isinstance(data, dict):
            raise ValueError("Payload CoAP doit être un objet JSON")
        return data
