from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


Protocol = Literal["MQTT", "HTTP", "COAP"]


class DeviceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    device_type: str = Field(..., min_length=1, max_length=80)
    protocol: Protocol
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    mqtt_topic: str | None = Field(default=None, max_length=255)
    http_endpoint_hint: str | None = Field(default=None, max_length=255)
    coap_resource: str | None = Field(default=None, max_length=255)
    metadata_json: dict[str, Any] | None = None

    @field_validator("protocol")
    @classmethod
    def normalize_protocol(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def validate_protocol_fields(self):
        proto = self.protocol.upper()
        if proto == "MQTT" and not self.mqtt_topic:
            raise ValueError("mqtt_topic est requis pour un appareil MQTT")
        if proto == "HTTP" and not self.http_endpoint_hint:
            # convenience: allow empty, will be filled in service
            pass
        if proto == "COAP" and not self.coap_resource:
            # allow empty, service can default
            pass
        if proto != "MQTT":
            self.mqtt_topic = self.mqtt_topic or None
        if proto != "COAP":
            self.coap_resource = self.coap_resource or None
        return self


class DeviceCreate(DeviceBase):
    pass


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    device_type: str | None = Field(default=None, min_length=1, max_length=80)
    protocol: Protocol | None = None
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None
    mqtt_topic: str | None = Field(default=None, max_length=255)
    http_endpoint_hint: str | None = Field(default=None, max_length=255)
    coap_resource: str | None = Field(default=None, max_length=255)
    metadata_json: dict[str, Any] | None = None

    @field_validator("protocol")
    @classmethod
    def normalize_protocol(cls, v: str | None) -> str | None:
        return v.upper() if v else v


class DeviceOut(DeviceBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
