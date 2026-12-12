# =============================================================================
# mqtt_manager.py — Réception des mesures envoyées en MQTT
# -----------------------------------------------------------------------------
# Rappel MQTT (en simple) :
#   - Les capteurs ne parlent pas directement au backend. Ils "publient" leurs
#     messages sur un serveur intermédiaire appelé BROKER (ici Mosquitto).
#   - Chaque message est rangé sous une "adresse" appelée TOPIC,
#     par exemple : iot/devices/1/telemetry
#   - Le backend "s'abonne" (subscribe) aux topics qui l'intéressent : le broker
#     lui fait alors suivre chaque message publié sur ces topics.
#
# Ce fichier contient le client MQTT du backend : il se connecte au broker,
# s'abonne aux bons topics, et transmet chaque message reçu au service métier
# commun (measurement_service), exactement comme HTTP et CoAP.
# =============================================================================

import logging
import threading
from typing import Optional

import paho.mqtt.client as mqtt
# topic_matches_sub(abonnement, topic) répond à la question :
# "ce topic est-il déjà couvert par cet abonnement ?"
# Exemple : topic_matches_sub("iot/devices/+/telemetry", "iot/devices/1/telemetry") -> True
from paho.mqtt.client import topic_matches_sub

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service
from backend.app.adapters.mqtt_adapter import MQTTAdapter

logger = logging.getLogger(__name__)


class MQTTManager:
    """Gère toute la vie du client MQTT : connexion, abonnements, réception."""

    def __init__(self) -> None:
        self.client: Optional[mqtt.Client] = None  # le client paho (créé au démarrage)
        self.adapter = MQTTAdapter()               # transforme le message brut en dictionnaire Python
        # Le "verrou" (lock) empêche deux threads (FastAPI et paho) de modifier
        # les abonnements en même temps.
        self._lock = threading.Lock()
        # Topics personnalisés auxquels on est actuellement abonné (en plus du joker)
        self._custom_topics: set[str] = set()
        self.connected = False                     # affiché par /health et dans l'interface
        self.enabled = settings.mqtt_enabled       # MQTT peut être désactivé dans le fichier .env

    def _wildcard_topic(self) -> str:
        """Abonnement générique qui couvre tous les appareils "standard".

        Le "+" est un joker MQTT qui veut dire "n'importe quel mot à cet endroit".
        Avec le préfixe par défaut on obtient : iot/devices/+/telemetry
        qui couvre iot/devices/1/telemetry, iot/devices/2/telemetry, etc.
        """
        return f"{settings.mqtt_topic_prefix}/+/telemetry"

    def start(self) -> None:
        """Appelée une seule fois au démarrage de l'application (voir main.py)."""
        if not self.enabled:
            logger.info("MQTT désactivé (MQTT_ENABLED=false)")
            return
        # Création du client. VERSION2 = nouvelle façon d'écrire les fonctions de rappel
        # (callbacks) dans paho-mqtt 2.x.
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=settings.mqtt_client_id)
        except Exception:
            # Repli pour les anciennes versions de paho
            self.client = mqtt.Client(client_id=settings.mqtt_client_id)

        # On indique à paho quelles fonctions appeler quand un événement arrive :
        self.client.on_connect = self._on_connect        # connexion réussie (ou refusée)
        self.client.on_disconnect = self._on_disconnect  # connexion perdue
        self.client.on_message = self._on_message        # un message vient d'arriver

        try:
            # connect_async : on demande la connexion SANS attendre la réponse.
            # Si le broker est éteint, le backend démarre quand même.
            self.client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=60)
            # loop_start : paho lance son propre fil d'exécution (thread) en arrière-plan.
            # Ce thread écoute le réseau, appelle nos fonctions _on_..., et se
            # reconnecte tout seul si la connexion tombe.
            self.client.loop_start()
            logger.info("Client MQTT démarré (connexion async vers %s:%s)", settings.mqtt_host, settings.mqtt_port)
        except Exception as e:
            logger.error("Impossible de démarrer le client MQTT: %s", e)

    def stop(self) -> None:
        """Appelée à l'arrêt de l'application : on coupe proprement."""
        if not self.client:
            return
        try:
            self.client.loop_stop()
            self.client.disconnect()
            logger.info("Client MQTT arrêté")
        except Exception as e:
            logger.warning("Erreur à l'arrêt MQTT: %s", e)

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        """Appelée par paho à chaque connexion (et à chaque reconnexion) au broker."""
        # reason_code == 0 signifie "connexion acceptée"
        ok = getattr(reason_code, "value", reason_code) == 0
        self.connected = ok
        if ok:
            logger.info("Connecté au broker MQTT")
            # 1) Abonnement générique : couvre tous les topics du type iot/devices/<id>/telemetry
            topic = self._wildcard_topic()
            client.subscribe(topic)
            logger.info("Abonné au topic MQTT: %s", topic)
            # 2) Abonnement aux topics personnalisés des appareils (ex : usine/ligne1/temp).
            #    On refait les abonnements à chaque reconnexion, car le broker les oublie :
            #    on repart donc d'une liste vide.
            with self._lock:
                self._custom_topics.clear()
            self.refresh_subscriptions()
        else:
            logger.error("Échec connexion MQTT: %s", reason_code)

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None):
        """Appelée par paho quand la connexion est perdue (paho retentera tout seul)."""
        self.connected = False
        logger.warning("Déconnecté du broker MQTT: %s", reason_code)

    def refresh_subscriptions(self) -> None:
        """Met les abonnements MQTT en accord avec les appareils enregistrés en base.

        Appelée :
          - à chaque connexion au broker (voir _on_connect) ;
          - après chaque création / modification / suppression d'appareil
            (voir api/routes/devices.py) -> un nouveau topic est écouté
            immédiatement, SANS redémarrer le backend.

        Fonctionnement (comparaison de deux listes) :
          - "voulus"  = topics personnalisés des appareils MQTT actifs ;
          - "actuels" = topics auxquels on est déjà abonné ;
          -> on s'abonne aux topics voulus mais pas encore actuels,
          -> on se désabonne des topics actuels qui ne sont plus voulus
             (appareil supprimé, désactivé, ou topic modifié).

        ANTI-DOUBLON : un topic déjà couvert par l'abonnement générique
        (iot/devices/+/telemetry) n'est pas ajouté. Sinon le backend serait abonné
        deux fois au même topic, le broker enverrait deux copies de chaque message
        et chaque mesure serait enregistrée deux fois.
        """
        if not self.client or not self.connected:
            return  # pas connecté : _on_connect refera ce travail à la connexion
        wildcard = self._wildcard_topic()
        db = SessionLocal()  # ouverture d'une connexion à la base (fermée dans le finally)
        try:
            devices = device_service.list_devices(db, protocol="MQTT", is_active=True)
            wanted: dict[str, int] = {}  # topic -> id de l'appareil (pour les logs)
            for d in devices:
                if not d.mqtt_topic:
                    continue
                if topic_matches_sub(wildcard, d.mqtt_topic):
                    # Déjà reçu grâce à l'abonnement générique : pas d'abonnement en double.
                    continue
                wanted[d.mqtt_topic] = d.id
        finally:
            db.close()

        with self._lock:
            # Nouveaux topics à écouter
            for topic in set(wanted) - self._custom_topics:
                try:
                    rc, _mid = self.client.subscribe(topic)
                    if rc == mqtt.MQTT_ERR_SUCCESS:
                        self._custom_topics.add(topic)
                        logger.info("Abonnement MQTT device #%s topic=%s", wanted[topic], topic)
                    else:
                        logger.warning("Abonnement MQTT refusé pour %s (code %s)", topic, rc)
                except Exception as e:
                    logger.warning("Impossible de s'abonner à %s: %s", topic, e)
            # Topics qui ne servent plus
            for topic in self._custom_topics - set(wanted):
                try:
                    self.client.unsubscribe(topic)
                    logger.info("Désabonnement MQTT topic=%s (plus utilisé)", topic)
                except Exception as e:
                    logger.warning("Impossible de se désabonner de %s: %s", topic, e)
                self._custom_topics.discard(topic)

    def _on_message(self, client, userdata, msg):
        """Appelée par paho pour CHAQUE message reçu. C'est le cœur de l'ingestion MQTT.

        Étapes : trouver l'appareil -> vérifier qu'il a le droit d'envoyer ->
        lire le JSON -> donner les données au service commun qui valide,
        enregistre et vérifie les alertes.
        """
        topic = msg.topic         # ex : "iot/devices/1/telemetry"
        payload_raw = msg.payload # contenu brut du message (des octets, normalement du JSON)
        logger.info("Message MQTT reçu topic=%s", topic)
        # Chaque message a sa propre session de base de données
        # (on est dans le thread de paho, pas dans celui de FastAPI).
        db = SessionLocal()
        try:
            # 1) Trouver l'appareil UNIQUEMENT grâce au topic configuré en base.
            #    (Avant, on devinait aussi l'appareil à partir du numéro dans
            #    iot/devices/<id>/telemetry : un appareil dont on avait changé le topic
            #    continuait donc d'accepter des messages sur l'ancien topic.)
            device = device_service.get_device_by_mqtt_topic(db, topic)
            # 2) Contrôles : appareil connu, bien configuré en MQTT, et actif.
            #    En cas de problème, on ignore le message et on l'écrit dans les logs.
            if not device:
                logger.warning("MQTT: aucun appareil trouvé pour topic=%s (message ignoré)", topic)
                return
            if device.protocol.upper() != "MQTT":
                logger.warning("MQTT: appareil #%s n'est pas de protocole MQTT (ignoré)", device.id)
                return
            if not device.is_active:
                logger.warning("MQTT: appareil #%s désactivé (ignoré)", device.id)
                return

            # 3) L'adaptateur transforme les octets JSON en dictionnaire Python.
            payload = self.adapter.parse_message(payload_raw)
            # 4) Service commun aux 3 protocoles : normalise, valide, enregistre, évalue les alertes.
            created = measurement_service.ingest_measurements(db, device, payload, protocol="MQTT")
            logger.info("MQTT: %s mesure(s) enregistrée(s) pour device #%s", len(created), device.id)
        except Exception as e:
            # Un message invalide ne doit jamais faire planter le backend :
            # on note l'erreur et on annule les écritures en cours (rollback).
            logger.error("Erreur traitement message MQTT topic=%s: %s", topic, e)
            db.rollback()
        finally:
            db.close()


# Instance unique ("singleton") partagée par toute l'application.
mqtt_manager = MQTTManager()
