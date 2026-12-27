from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class MessagePreviewRequest(BaseModel):
    message_format: str = "json"
    mapping_spec: dict[str, Any] | None = None
    sample: Any = None
    device_id: int | None = None
    protocol: str | None = None


class MessagePreviewResponse(BaseModel):
    ok: bool
    message_format: str
    records: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[dict[str, Any]] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)
