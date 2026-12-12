# =============================================================================
# schemas/measurement.py — Format JSON des mesures
# =============================================================================

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class MeasurementIngest(BaseModel):
    """Description des formats d'envoi acceptés (documentation ; non utilisé
    directement par les routes, la validation réelle est dans measurement_service).
    Accepts either:
      - {"temperature": 25.4, "humidity": 60, "timestamp": "..."}
      - {"measurements": [{"metric": "temperature", "value": 25.4, "unit": "C"}], "timestamp": "..."}
      - {"metric":"temperature","value":25.4,...}
    """
    timestamp: datetime | None = None
    measured_at: datetime | None = None
    metric: str | None = None
    value: float | None = None
    unit: str | None = None
    measurements: list[dict[str, Any]] | None = None

    model_config = {"extra": "allow"}  # autorise des champs supplémentaires


class MeasurementOut(BaseModel):
    """Mesure renvoyée par l'API (GET /api/v1/measurements)."""
    id: int
    device_id: int
    metric: str
    value: float
    unit: str | None = None
    protocol: str
    measured_at: datetime
    received_at: datetime

    class Config:
        from_attributes = True


class NormalizedMeasurement(BaseModel):
    """Le "modèle canonique" : la forme commune d'une mesure, quel que soit
    le protocole d'arrivée (documentation du format ; le service utilise un dict
    avec exactement ces clés)."""
    device_id: int
    protocol: str
    metric: str
    value: float
    unit: str | None = None
    measured_at: datetime
