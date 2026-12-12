from typing import Any, Protocol


class ProtocolAdapter(Protocol):
    def parse_message(self, raw_message: Any, device_config: dict) -> dict:
        """Convert raw message to canonical ingest payload."""
        ...
