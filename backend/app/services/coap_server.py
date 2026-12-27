# =============================================================================
# coap_server.py — Serveur CoAP intégré au backend
# -----------------------------------------------------------------------------
# Rappel CoAP (en simple) :
#   - CoAP ressemble à HTTP (méthodes GET/POST/PUT, adresses de "ressources"),
#     mais il est beaucoup plus léger et utilise UDP au lieu de TCP.
#     Il est conçu pour les petits objets connectés (peu de mémoire, peu de batterie).
#   - Adresse type : coap://127.0.0.1:5683/iot/devices/3/telemetry
#   - Les codes de réponse s'écrivent 2.01 (créé), 4.04 (introuvable)...
#     comme 201 et 404 en HTTP.
#
# La bibliothèque aiocoap fournit le serveur. Ici on définit :
#   - CoAPTelemetryResource : ce qu'on fait quand une mesure arrive
#   - DynamicCoAPSite       : "l'aiguilleur" qui envoie les requêtes vers ce traitement
#   - CoAPManager           : démarrage / arrêt du serveur
#
# async / await : aiocoap fonctionne en "asynchrone" : pendant qu'une requête
# attend (réseau, base...), le serveur peut en traiter d'autres.
# =============================================================================

import asyncio
import json
import logging
from typing import Optional

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service
from backend.app.adapters.coap_adapter import CoAPAdapter

logger = logging.getLogger(__name__)

# Si aiocoap n'est pas installé, le backend démarre quand même (sans CoAP)
try:
    import aiocoap.resource as resource
    import aiocoap
except Exception:  # pragma: no cover
    aiocoap = None
    resource = None


class CoAPTelemetryResource(resource.Resource if resource else object):
    """Handles CoAP POST/PUT for telemetry payloads."""

    def __init__(self, manager: "CoAPManager"):
        if resource:
            super().__init__()
        self.manager = manager
        self.adapter = CoAPAdapter()

    # aiocoap appelle render_post pour une requête POST et render_put pour un PUT.
    # Les deux font la même chose. (Un GET reçoit automatiquement 4.05 "méthode non autorisée".)
    async def render_post(self, request):
        return await self._handle(request)

    async def render_put(self, request):
        return await self._handle(request)

    async def _handle(self, request):
        if aiocoap is None:
            return
        # Reconstitue le chemin demandé, ex : "/iot/devices/3/telemetry"
        path = "/" + "/".join(request.opt.uri_path)
        # Le contenu (request.payload) est décodé plus bas par l'adaptateur, À L'INTÉRIEUR
        # du try : un contenu illisible (pas du texte UTF-8) donne donc une réponse
        # claire 4.00 au lieu d'une erreur serveur 5.00.
        logger.info("CoAP requête reçue path=%s", path)

        def _process():
            """Traitement complet d'une mesure. Retourne (succès ?, code CoAP, corps JSON)."""
            db = SessionLocal()
            try:
                # 1) Quel appareil correspond à ce chemin ?
                device = self.manager.resolve_device(db, path)
                if not device:
                    return (False, 4.04, {"error": "Appareil CoAP introuvable pour cette ressource"})
                # 2) Contrôles : bon protocole et appareil actif
                if device.protocol.upper() != "COAP":
                    return (False, 4.00, {"error": "L'appareil ne correspond pas au protocole COAP"})
                if not device.is_active:
                    return (False, 4.03, {"error": "Appareil désactivé"})
                # 3-4) Decodage selon format/mapping du device (legacy JSON conserve), puis ingestion commune.
                created = measurement_service.ingest_raw_message(db, device, request.payload, protocol="COAP")
                return (True, 2.01, {"status": "success", "device_id": device.id, "accepted_measurements": len(created)})
            except ValueError as e:
                db.rollback()  # données invalides -> 4.00 Bad Request
                return (False, 4.00, {"error": str(e)})
            except PermissionError as e:
                db.rollback()  # refusé -> 4.03 Forbidden
                return (False, 4.03, {"error": str(e)})
            except Exception as e:
                db.rollback()  # erreur imprévue -> 5.00
                logger.error("Erreur CoAP: %s", e)
                return (False, 5.00, {"error": "Erreur interne"})
            finally:
                db.close()

        # La base de données est "synchrone" (elle bloque pendant qu'elle travaille).
        # asyncio.to_thread l'exécute dans un thread à part pour ne pas bloquer le serveur CoAP.
        ok, code, body = await asyncio.to_thread(_process)
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        # Traduction de nos codes (2.01, 4.04...) en codes aiocoap
        Code = aiocoap.numbers.codes.Code
        code_map = {
            2.01: Code.CREATED,
            2.04: Code.CHANGED,
            4.00: Code.BAD_REQUEST,
            4.03: Code.FORBIDDEN,
            4.04: Code.NOT_FOUND,
            5.00: Code.INTERNAL_SERVER_ERROR,
        }
        return aiocoap.Message(code=code_map.get(code, Code.BAD_REQUEST), payload=payload)


class DynamicCoAPSite(resource.Site if resource else object):
    """Site that routes /iot/devices/<id>/telemetry and configured CoAP resources to telemetry resource.

    Un "Site" aiocoap est normalement une liste fixe de chemins. Ici les chemins
    dépendent des appareils en base (ils peuvent être créés à tout moment),
    donc on remplace la méthode d'aiguillage par la nôtre.
    """

    def __init__(self, manager: "CoAPManager"):
        if resource:
            super().__init__()
        self.manager = manager
        self.telemetry = CoAPTelemetryResource(manager)

    def _find_child_and_pathstripped_message(self, request):
        """Méthode interne d'aiocoap (version 0.4.x) qui choisit QUI traite la requête.
        On la redéfinit pour envoyer les chemins de télémétrie vers self.telemetry."""
        path = tuple(request.opt.uri_path)  # ex : ("iot", "devices", "3", "telemetry")
        original_uri = getattr(request, "_original_request_uri", request.get_request_uri(local_is_server=True))

        def _ret():
            # Keep full path so the telemetry handler can identify the device/resource
            req = request.copy(uri_path=path)
            req._original_request_uri = original_uri
            return self.telemetry, req

        # Cas 1 : chemin standard /iot/devices/{id}/telemetry
        if len(path) == 4 and path[0] == "iot" and path[1] == "devices" and path[3] == "telemetry":
            return _ret()
        # Cas 2 : ressource personnalisée enregistrée en base (ex : /sensors/lab/air)
        if path:
            db = SessionLocal()
            try:
                p = "/" + "/".join(path)
                dev = device_service.get_device_by_coap_resource(db, p)
            finally:
                db.close()
            if dev:
                return _ret()
        # Cas 3 : tout autre chemin /iot/... -> le traitement répondra proprement 4.04
        if len(path) >= 2 and path[0] == "iot":
            return _ret()
        # Sinon : comportement normal d'aiocoap (4.04)
        return super()._find_child_and_pathstripped_message(request)


class CoAPManager:
    def __init__(self) -> None:
        self.context: Optional[object] = None  # le serveur aiocoap une fois démarré
        self.enabled = settings.coap_enabled
        self.running = False                   # affiché par /health

    def resolve_device(self, db, path: str):
        """Trouve l'appareil à partir du chemin CoAP demandé."""
        # 1) exact configured resource match
        device = device_service.get_device_by_coap_resource(db, path)
        if device:
            return device
        # 2) pattern /iot/devices/{id}/telemetry : on lit l'id dans le chemin
        parts = [p for p in path.strip("/").split("/") if p]
        if len(parts) == 4 and parts[0] == "iot" and parts[1] == "devices" and parts[3] == "telemetry":
            try:
                device_id = int(parts[2])
            except ValueError:
                return None  # "abc" n'est pas un numéro
            return device_service.get_device(db, device_id)
        return None

    async def start(self) -> None:
        """Démarre le serveur CoAP (appelée au lancement de l'application)."""
        if not self.enabled:
            logger.info("CoAP désactivé (COAP_ENABLED=false)")
            return
        if aiocoap is None:
            logger.warning("aiocoap n'est pas installé; serveur CoAP non démarré")
            return
        # On essaie l'adresse configurée, puis une adresse de secours
        # (certaines machines Windows refusent 0.0.0.0 avec aiocoap).
        # Bind explicite. Pas d'élargissement silencieux.
        bind_host = settings.coap_host
        candidates = [bind_host]
        if getattr(settings, 'coap_allow_loopback_fallback', False) and bind_host != "127.0.0.1":
            candidates.append("127.0.0.1")
            logger.warning("CoAP fallback loopback activé explicitement (COAP_ALLOW_LOOPBACK_FALLBACK=true)")
        last_err = None
        self.bound_host = None
        for host in candidates:
            try:
                site = DynamicCoAPSite(self)
                self.context = await aiocoap.Context.create_server_context(site, bind=(host, settings.coap_port))
                self.running = True
                self.bound_host = host
                if host != bind_host:
                    logger.warning("CoAP bind demandé=%s mais bind effectif=%s (fallback explicite)", bind_host, host)
                logger.info("Serveur CoAP démarré sur %s:%s", host, settings.coap_port)
                return
            except Exception as e:
                last_err = e
                logger.warning("Échec démarrage CoAP sur %s:%s -> %s", host, settings.coap_port, e)
        # Si le port est occupé : on le signale, mais le reste de l'application continue
        logger.error("Impossible de démarrer le serveur CoAP: %s", last_err)
        self.running = False
        self.bound_host = None

    async def stop(self) -> None:
        """Arrête proprement le serveur CoAP."""
        if self.context:
            try:
                await self.context.shutdown()
                logger.info("Serveur CoAP arrêté")
            except Exception as e:
                logger.warning("Erreur arrêt CoAP: %s", e)
        self.running = False


# Instance unique utilisée par main.py
coap_manager = CoAPManager()
