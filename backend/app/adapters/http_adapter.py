from typing import Any


class HTTPAdapter:
    """Adapter for HTTP ingestion payloads.
    Accepts JSON dict payloads and returns a dict ready for normalization.
    """

    def parse_message(self, raw_message: Any, device_config: dict | None = None) -> dict:
        if not isinstance(raw_message, dict):
            raise ValueError("Payload HTTP invalide: un objet JSON est requis")
        # pass-through; normalization service handles supported formats
        return raw_message
