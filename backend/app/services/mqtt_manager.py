import json
import logging
import threading
from typing import Optional

import paho.mqtt.client as mqtt

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service
from backend.app.adapters.mqtt_adapter import MQTTAdapter

logger = logging.getLogger(__name__)


class MQTTManager:
    def __init__(self) -> None:
        self.client: Optional[mqtt.Client] = None
        self.adapter = MQTTAdapter()
        self._lock = threading.Lock()
        self.connected = False
        self.enabled = settings.mqtt_enabled

    def start(self) -> None:
        if not self.enabled:
            logger.info("MQTT désactivé (MQTT_ENABLED=false)")
            return
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=settings.mqtt_client_id)
        except Exception:
            # fallback for older paho
            self.client = mqtt.Client(client_id=settings.mqtt_client_id)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        try:
            self.client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=60)
            self.client.loop_start()
            logger.info("Client MQTT démarré (connexion async vers %s:%s)", settings.mqtt_host, settings.mqtt_port)
        except Exception as e:
            logger.error("Impossible de démarrer le client MQTT: %s", e)

    def stop(self) -> None:
        if not self.client:
            return
        try:
            self.client.loop_stop()
            self.client.disconnect()
            logger.info("Client MQTT arrêté")
        except Exception as e:
            logger.warning("Erreur à l'arrêt MQTT: %s", e)

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        ok = getattr(reason_code, "value", reason_code) == 0
        self.connected = ok
        if ok:
            logger.info("Connecté au broker MQTT")
            # Subscribe to wildcard for demo + configured prefix
            topic = f"{settings.mqtt_topic_prefix}/+/telemetry"
            client.subscribe(topic)
            logger.info("Abonné au topic MQTT: %s", topic)
            # also subscribe to custom topics from DB
            self.refresh_subscriptions()
        else:
            logger.error("Échec connexion MQTT: %s", reason_code)

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None):
        self.connected = False
        logger.warning("Déconnecté du broker MQTT: %s", reason_code)

    def refresh_subscriptions(self) -> None:
        if not self.client:
            return
        db = SessionLocal()
        try:
            devices = device_service.list_devices(db, protocol="MQTT", is_active=True)
            for d in devices:
                if d.mqtt_topic:
                    try:
                        self.client.subscribe(d.mqtt_topic)
                        logger.info("Abonnement MQTT device #%s topic=%s", d.id, d.mqtt_topic)
                    except Exception as e:
                        logger.warning("Impossible de s'abonner à %s: %s", d.mqtt_topic, e)
        finally:
            db.close()

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        payload_raw = msg.payload
        logger.info("Message MQTT reçu topic=%s", topic)
        db = SessionLocal()
        try:
            device = device_service.get_device_by_mqtt_topic(db, topic)
            # fallback: try to extract device id from topic pattern iot/devices/{id}/telemetry
            if not device:
                parts = topic.strip("/").split("/")
                # expected ... devices / <id> / telemetry
                if len(parts) >= 3 and parts[-1] == "telemetry":
                    try:
                        dev_id = int(parts[-2])
                        device = device_service.get_device(db, dev_id)
                    except ValueError:
                        device = None
            if not device:
                logger.warning("MQTT: aucun appareil trouvé pour topic=%s (message ignoré)", topic)
                return
            if device.protocol.upper() != "MQTT":
                logger.warning("MQTT: appareil #%s n'est pas de protocole MQTT (ignoré)", device.id)
                return
            if not device.is_active:
                logger.warning("MQTT: appareil #%s désactivé (ignoré)", device.id)
                return

            payload = self.adapter.parse_message(payload_raw)
            created = measurement_service.ingest_measurements(db, device, payload, protocol="MQTT")
            logger.info("MQTT: %s mesure(s) enregistrée(s) pour device #%s", len(created), device.id)
        except Exception as e:
            logger.error("Erreur traitement message MQTT topic=%s: %s", topic, e)
            db.rollback()
        finally:
            db.close()


mqtt_manager = MQTTManager()
