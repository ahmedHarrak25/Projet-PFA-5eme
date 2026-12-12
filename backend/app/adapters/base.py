# =============================================================================
# adapters/base.py — Le "contrat" commun à tous les adaptateurs
# -----------------------------------------------------------------------------
# Un ADAPTATEUR traduit un message propre à un protocole (MQTT, HTTP, CoAP)
# en un dictionnaire Python que le service commun sait traiter.
# Tous les adaptateurs ont la même méthode parse_message(...).
# Pour ajouter un nouveau protocole, on écrit un nouvel adaptateur avec cette
# même méthode, sans toucher au stockage ni aux alertes.
#
# typing.Protocol : on décrit seulement "la forme" attendue d'un adaptateur
# (quelles méthodes il doit avoir), sans imposer d'héritage.
# =============================================================================

from typing import Any, Protocol


class ProtocolAdapter(Protocol):
    def parse_message(self, raw_message: Any, device_config: dict) -> dict:
        """Convert raw message to canonical ingest payload."""
        ...
