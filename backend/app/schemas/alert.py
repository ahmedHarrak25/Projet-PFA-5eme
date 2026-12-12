from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


Operator = Literal["gt", "gte", "lt", "lte"]
Severity = Literal["info", "warning", "critical"]


class AlertRuleCreate(BaseModel):
    device_id: int
    metric: str = Field(..., min_length=1, max_length=80)
    operator: Operator
    threshold: float
    severity: Severity = "warning"
    is_active: bool = True


class AlertRuleUpdate(BaseModel):
    metric: str | None = Field(default=None, min_length=1, max_length=80)
    operator: Operator | None = None
    threshold: float | None = None
    severity: Severity | None = None
    is_active: bool | None = None


class AlertRuleOut(BaseModel):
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

    class Config:
        from_attributes = True
