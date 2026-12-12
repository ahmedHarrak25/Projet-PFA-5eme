# =============================================================================
# config.py — Paramètres de l'application
# -----------------------------------------------------------------------------
# Toutes les valeurs ci-dessous sont des valeurs PAR DÉFAUT.
# Elles peuvent être remplacées sans toucher au code, via le fichier .env
# (ex : MQTT_PORT=1884). C'est ce qui rend la plateforme "configurable".
# pydantic-settings lit automatiquement le .env et vérifie les types
# (ex : MQTT_PORT doit être un nombre).
# =============================================================================

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    # --- Application ---
    app_name: str = "Universal IoT Platform"
    app_env: str = "dev"
    api_prefix: str = "/api/v1"  # toutes les routes de l'API commencent par ce préfixe
    database_url: str = "sqlite:///./data/iot_platform.db"  # fichier de base SQLite
    # Sites web autorisés à appeler l'API depuis un navigateur (sécurité CORS)
    cors_origins: str = "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8000,http://localhost:8000,null"

    # --- MQTT : où se trouve le broker et quels topics écouter ---
    mqtt_enabled: bool = True
    mqtt_host: str = "127.0.0.1"
    mqtt_port: int = 1883
    mqtt_topic_prefix: str = "iot/devices"  # donne l'abonnement générique iot/devices/+/telemetry
    mqtt_client_id: str = "iot-platform-backend"  # nom du backend auprès du broker

    # --- CoAP : adresse et port du serveur CoAP intégré au backend ---
    coap_enabled: bool = True
    coap_host: str = "127.0.0.1"
    coap_port: int = 5683  # port standard de CoAP (UDP)

    # Lecture du fichier .env ; les variables inconnues sont ignorées
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins_list(self) -> list[str]:
        """Transforme "a,b,c" en ["a", "b", "c"]."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


# Objet unique importé partout : `from backend.app.core.config import settings`
settings = Settings()
