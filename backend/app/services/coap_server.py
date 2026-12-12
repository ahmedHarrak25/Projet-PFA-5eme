import asyncio
import json
import logging
from typing import Optional

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service
from backend.app.adapters.coap_adapter import CoAPAdapter

logger = logging.getLogger(__name__)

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

    async def render_post(self, request):
        return await self._handle(request)

    async def render_put(self, request):
        return await self._handle(request)

    async def _handle(self, request):
        if aiocoap is None:
            return
        path = "/" + "/".join(request.opt.uri_path)
        payload_text = request.payload.decode("utf-8") if request.payload else ""
        logger.info("CoAP requête reçue path=%s", path)

        def _process():
            db = SessionLocal()
            try:
                device = self.manager.resolve_device(db, path)
                if not device:
                    return (False, 4.04, {"error": "Appareil CoAP introuvable pour cette ressource"})
                if device.protocol.upper() != "COAP":
                    return (False, 4.00, {"error": "L'appareil ne correspond pas au protocole COAP"})
                if not device.is_active:
                    return (False, 4.03, {"error": "Appareil désactivé"})
                payload = self.adapter.parse_message(request.payload)
                created = measurement_service.ingest_measurements(db, device, payload, protocol="COAP")
                return (True, 2.01, {"status": "success", "device_id": device.id, "accepted_measurements": len(created)})
            except ValueError as e:
                db.rollback()
                return (False, 4.00, {"error": str(e)})
            except PermissionError as e:
                db.rollback()
                return (False, 4.03, {"error": str(e)})
            except Exception as e:
                db.rollback()
                logger.error("Erreur CoAP: %s", e)
                return (False, 5.00, {"error": "Erreur interne"})
            finally:
                db.close()

        ok, code, body = await asyncio.to_thread(_process)
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        # Map our simple codes to aiocoap codes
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
    """Site that routes /iot/devices/<id>/telemetry and configured CoAP resources to telemetry resource."""

    def __init__(self, manager: "CoAPManager"):
        if resource:
            super().__init__()
        self.manager = manager
        self.telemetry = CoAPTelemetryResource(manager)

    def _find_child_and_pathstripped_message(self, request):
        path = tuple(request.opt.uri_path)
        original_uri = getattr(request, "_original_request_uri", request.get_request_uri(local_is_server=True))

        def _ret():
            # Keep full path so the telemetry handler can identify the device/resource
            req = request.copy(uri_path=path)
            req._original_request_uri = original_uri
            return self.telemetry, req

        # Match /iot/devices/{id}/telemetry
        if len(path) == 4 and path[0] == "iot" and path[1] == "devices" and path[3] == "telemetry":
            return _ret()
        # Match any configured custom resource path from DB
        if path:
            db = SessionLocal()
            try:
                p = "/" + "/".join(path)
                dev = device_service.get_device_by_coap_resource(db, p)
            finally:
                db.close()
            if dev:
                return _ret()
        # Fallback: any /iot/* path goes to telemetry handler which will return a clean 4.04
        if len(path) >= 2 and path[0] == "iot":
            return _ret()
        # Fall back to default Site behavior
        return super()._find_child_and_pathstripped_message(request)


class CoAPManager:
    def __init__(self) -> None:
        self.context: Optional[object] = None
        self.enabled = settings.coap_enabled
        self.running = False

    def resolve_device(self, db, path: str):
        # 1) exact configured resource match
        device = device_service.get_device_by_coap_resource(db, path)
        if device:
            return device
        # 2) pattern /iot/devices/{id}/telemetry
        parts = [p for p in path.strip("/").split("/") if p]
        if len(parts) == 4 and parts[0] == "iot" and parts[1] == "devices" and parts[3] == "telemetry":
            try:
                device_id = int(parts[2])
            except ValueError:
                return None
            return device_service.get_device(db, device_id)
        return None

    async def start(self) -> None:
        if not self.enabled:
            logger.info("CoAP désactivé (COAP_ENABLED=false)")
            return
        if aiocoap is None:
            logger.warning("aiocoap n'est pas installé; serveur CoAP non démarré")
            return
        bind_host = settings.coap_host
        candidates = [bind_host]
        if bind_host == "0.0.0.0":
            candidates.append("127.0.0.1")
        elif bind_host == "127.0.0.1":
            candidates.append("0.0.0.0")
        last_err = None
        for host in candidates:
            try:
                site = DynamicCoAPSite(self)
                self.context = await aiocoap.Context.create_server_context(site, bind=(host, settings.coap_port))
                self.running = True
                logger.info("Serveur CoAP démarré sur %s:%s", host, settings.coap_port)
                return
            except Exception as e:
                last_err = e
                logger.warning("Échec démarrage CoAP sur %s:%s -> %s", host, settings.coap_port, e)
        logger.error("Impossible de démarrer le serveur CoAP: %s", last_err)
        self.running = False

    async def stop(self) -> None:
        if self.context:
            try:
                await self.context.shutdown()
                logger.info("Serveur CoAP arrêté")
            except Exception as e:
                logger.warning("Erreur arrêt CoAP: %s", e)
        self.running = False


coap_manager = CoAPManager()
