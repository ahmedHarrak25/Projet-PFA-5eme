from __future__ import annotations

import asyncio
import logging

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service

logger = logging.getLogger(__name__)


class UDPProtocol(asyncio.DatagramProtocol):
    def __init__(self, manager: "UDPManager"):
        self.manager = manager

    def datagram_received(self, data: bytes, addr):
        asyncio.create_task(self.manager.handle_datagram(data, addr))


class UDPManager:
    def __init__(self) -> None:
        self.enabled = settings.udp_enabled
        self.transport: asyncio.DatagramTransport | None = None
        self.running = False
        self.bound_host: str | None = None
        self._sem = asyncio.Semaphore(100)

    def _process_datagram(self, data: bytes) -> dict:
        if len(data) < 5:
            raise ValueError("Datagramme UDP trop court (device_id + payload requis)")
        if len(data) > settings.udp_max_datagram_size:
            raise ValueError("Datagramme UDP trop grand")
        device_id = int.from_bytes(data[:4], "big")
        payload = data[4:]
        db = SessionLocal()
        try:
            device = device_service.get_device(db, device_id)
            if not device:
                raise PermissionError(f"Appareil UDP introuvable: {device_id}")
            created = measurement_service.ingest_raw_message(db, device, payload, protocol="UDP")
            return {"status": "ok", "device_id": device_id, "accepted_measurements": len(created)}
        finally:
            db.close()

    async def handle_datagram(self, data: bytes, addr) -> None:
        async with self._sem:
            try:
                result = await asyncio.to_thread(self._process_datagram, data)
                logger.info("UDP %s -> %s", addr, result)
            except (ValueError, PermissionError) as e:
                logger.warning("UDP rejeté %s: %s", addr, e)
            except Exception as e:
                logger.error("UDP erreur inattendue %s: %s", addr, e)

    async def start(self) -> None:
        if not self.enabled:
            logger.info("UDP désactivé (UDP_ENABLED=false)")
            return
        try:
            loop = asyncio.get_running_loop()
            transport, _protocol = await loop.create_datagram_endpoint(
                lambda: UDPProtocol(self),
                local_addr=(settings.udp_host, settings.udp_port),
            )
            self.transport = transport
            self.running = True
            self.bound_host = settings.udp_host
            logger.info("Serveur UDP démarré sur %s:%s", settings.udp_host, settings.udp_port)
        except Exception as e:
            self.running = False
            logger.error("Impossible de démarrer le serveur UDP: %s", e)

    async def stop(self) -> None:
        if self.transport:
            self.transport.close()
            logger.info("Serveur UDP arrêté")
        self.running = False


udp_manager = UDPManager()
