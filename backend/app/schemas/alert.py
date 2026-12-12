# =============================================================================
# schemas/alert.py — Format JSON des règles d'alerte et des alertes
# (voir schemas/device.py pour le principe des schémas Pydantic)
# =============================================================================

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


# Opérateurs de comparaison acceptés : gt (>), gte (>=), lt (<), lte (<=)
Operator = Literal["gt", "gte", "lt", "lte"]
# Niveaux de gravité acceptés
Severity = Literal["info", "warning", "critical"]


class AlertRuleCreate(BaseModel):
    """JSON attendu pour créer une règle, ex :
    {"device_id": 1, "metric": "temperature", "operator": "gt", "threshold": 30}"""
    device_id: int
    metric: str = Field(..., min_length=1, max_length=80)
    operator: Operator
    threshold: float
    severity: Severity = "warning"
    is_active: bool = True


class AlertRuleUpdate(BaseModel):
    """Modification partielle d'une règle : tous les champs sont facultatifs."""
    metric: str | None = Field(default=None, min_length=1, max_length=80)
    operator: Operator | None = None
    threshold: float | None = None
    severity: Severity | None = None
    is_active: bool | None = None


class AlertRuleOut(BaseModel):
    """Règle renvoyée par l'API."""
    id: int
    device_id: int
    metric: str
    operator: str
    threshold: float
    severity: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AlertOut(BaseModel):
    """Alerte renvoyée par l'API."""
    id: int
    device_id: int
    measurement_id: int | None = None
    rule_id: int | None = None
    metric: str
    value: float
    threshold: float
    severity: str
    message: str
    status: str  # active ou resolved
    created_at: datetime
    resolved_at: datetime | None = None

    class Config:
        from_attributes = True
