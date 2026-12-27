# =============================================================================
# schemas/alert.py — Format JSON des règles d'alerte et des alertes
# =============================================================================

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator


Operator = Literal["gt", "gte", "lt", "lte", "eq"]
Severity = Literal["info", "warning", "critical"]
ConditionMode = Literal["all", "any"]


class AlertCondition(BaseModel):
    device_id: int
    metric: str = Field(..., min_length=1, max_length=80)
    operator: Operator
    threshold: float


class AlertRuleCreate(BaseModel):
    """Accepte ancien format (simple) ou nouveau format (conditions)."""
    device_id: int | None = None
    metric: str | None = Field(default=None, min_length=1, max_length=80)
    operator: Operator | None = None
    threshold: float | None = None
    severity: Severity = "warning"
    is_active: bool = True
    condition_mode: ConditionMode = "all"
    max_age_seconds: int | None = Field(default=None, ge=1)
    conditions: list[AlertCondition] | None = None

    @model_validator(mode="after")
    def normalize_conditions(self):
        if not self.conditions:
            if self.device_id is None or not self.metric or not self.operator or self.threshold is None:
                raise ValueError("Fournir soit conditions[], soit device_id/metric/operator/threshold")
            self.conditions = [AlertCondition(device_id=self.device_id, metric=self.metric, operator=self.operator, threshold=self.threshold)]
        # keep legacy primary fields from first condition for compatibility
        first = self.conditions[0]
        self.device_id = self.device_id or first.device_id
        self.metric = self.metric or first.metric
        self.operator = self.operator or first.operator
        self.threshold = self.threshold if self.threshold is not None else first.threshold
        return self


class AlertRuleUpdate(BaseModel):
    metric: str | None = Field(default=None, min_length=1, max_length=80)
    operator: Operator | None = None
    threshold: float | None = None
    severity: Severity | None = None
    is_active: bool | None = None
    condition_mode: ConditionMode | None = None
    max_age_seconds: int | None = Field(default=None, ge=1)
    conditions: list[AlertCondition] | None = None


class AlertRuleOut(BaseModel):
    id: int
    device_id: int
    metric: str
    operator: str
    threshold: float
    severity: str
    is_active: bool
    condition_mode: str = "all"
    max_age_seconds: int | None = None
    conditions: list[dict[str, Any]] | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class AlertOut(BaseModel):
    id: int
    device_id: int
    measurement_id: int | None = None
    rule_id: int | None = None
    metric: str
    value: float
    threshold: float
    severity: str
    message: str
    status: str
    created_at: datetime
    resolved_at: datetime | None = None
    trigger_snapshot: Any | None = None
    acknowledged_at: datetime | None = None
    note: str | None = None
    resolved_reason: str | None = None

    class Config:
        from_attributes = True
