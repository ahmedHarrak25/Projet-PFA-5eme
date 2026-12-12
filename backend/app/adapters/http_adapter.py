# =============================================================================
# adapters/http_adapter.py — Adaptateur HTTP
# -----------------------------------------------------------------------------
# En HTTP, FastAPI a déjà lu le JSON du corps de la requête et nous donne un
# dictionnaire. L'adaptateur vérifie juste que c'est bien un objet JSON {...}
# et le transmet tel quel ("pass-through").
# =============================================================================

from typing import Any


class HTTPAdapter:
    """Adapter for HTTP ingestion payloads.
    Accepts JSON dict payloads and returns a dict ready for normalization.
    """

    def parse_message(self, raw_message: Any, device_config: dict | None = None) -> dict:
        if not isinstance(raw_message, dict):
            raise ValueError("Payload HTTP invalide: un objet JSON est requis")
        # Rien à transformer : c'est le service de normalisation qui gère les formats acceptés
        return raw_message
