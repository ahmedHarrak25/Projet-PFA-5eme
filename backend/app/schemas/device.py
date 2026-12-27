# =============================================================================
# schemas/device.py — Format des données "appareil" échangées avec l'API
# -----------------------------------------------------------------------------
# Un "schéma" Pydantic décrit à quoi doit ressembler un JSON :
# champs obligatoires, types, longueurs max... Si le JSON reçu ne respecte pas
# le schéma, FastAPI répond automatiquement une erreur 422 (données invalides).
#   DeviceCreate : ce qu'on envoie pour CRÉER un appareil (POST)
#   DeviceUpdate : ce qu'on envoie pour MODIFIER (PUT) — tous les champs facultatifs
#   DeviceOut    : ce que l'API RENVOIE
# =============================================================================

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.services.mapping_service import validate_mapping_spec


# Literal = seules ces valeurs exactes sont acceptées
Protocol = Literal["MQTT", "HTTP", "COAP", "TCP", "UDP", "WEBSOCKET"]
MessageFormat = Literal["json", "binary", "csv", "key_value"]


class DeviceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)  # "..." = champ obligatoire
    device_type: str = Field(..., min_length=1, max_length=80)
    protocol: Protocol
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    mqtt_topic: str | None = Field(default=None, max_length=255)
    http_endpoint_hint: str | None = Field(default=None, max_length=255)
    coap_resource: str | None = Field(default=None, max_length=255)
    message_format: MessageFormat = "json"
    mapping_spec: dict[str, Any] | None = None
    metadata_json: dict[str, Any] | None = None

    @field_validator("protocol")
    @classmethod
    def normalize_protocol(cls, v: str) -> str:
        """Met le protocole en majuscules."""
        return v.upper()

    @field_validator("message_format")
    @classmethod
    def normalize_message_format(cls, v: str) -> str:
        return v.lower().strip()

    @model_validator(mode="after")
    def validate_protocol_fields(self):
        """Vérifie la cohérence entre le protocole et ses champs."""
        proto = self.protocol.upper()
        # Un appareil MQTT DOIT avoir un topic, sinon on ne saurait pas l'écouter
        if proto == "MQTT" and not self.mqtt_topic:
            raise ValueError("mqtt_topic est requis pour un appareil MQTT")
        if proto == "HTTP" and not self.http_endpoint_hint:
            # vide autorisé : le service générera /api/v1/ingest/http/{id}
            pass
        if proto == "COAP" and not self.coap_resource:
            # vide autorisé : le service générera /iot/devices/{id}/telemetry
            pass
        # Remarque : ces deux lignes transforment seulement "" en None ;
        # elles ne vident pas un topic rempli pour un appareil non-MQTT.
        if proto != "MQTT":
            self.mqtt_topic = self.mqtt_topic or None
        if proto != "COAP":
            self.coap_resource = self.coap_resource or None
        # Valide mapping_spec selon format (json sans mapping accepté pour legacy)
        self.mapping_spec = validate_mapping_spec(self.message_format, self.mapping_spec, allow_empty_json=True)
        return self


class DeviceCreate(DeviceBase):
    pass


class DeviceUpdate(BaseModel):
    # Tous les champs sont facultatifs : on n'envoie que ce qu'on veut modifier
    name: str | None = Field(default=None, min_length=1, max_length=120)
    device_type: str | None = Field(default=None, min_length=1, max_length=80)
    protocol: Protocol | None = None
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None
    mqtt_topic: str | None = Field(default=None, max_length=255)
    http_endpoint_hint: str | None = Field(default=None, max_length=255)
    coap_resource: str | None = Field(default=None, max_length=255)
    message_format: MessageFormat | None = None
    mapping_spec: dict[str, Any] | None = None
    metadata_json: dict[str, Any] | None = None

    @field_validator("protocol")
    @classmethod
    def normalize_protocol(cls, v: str | None) -> str | None:
        return v.upper() if v else v

    @field_validator("message_format")
    @classmethod
    def normalize_message_format(cls, v: str | None) -> str | None:
        return v.lower().strip() if isinstance(v, str) else v


class DeviceOut(DeviceBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        # Permet de construire la réponse directement depuis un objet Device de la base
        from_attributes = True
