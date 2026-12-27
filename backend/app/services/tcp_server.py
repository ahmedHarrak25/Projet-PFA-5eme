from __future__ import annotations

import asyncio
import logging

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service
from backend.app.services.socket_framing import read_framed_message, FramingError

logger = logging.getLogger(__name__)


class TCPManager:
    def __init__(self) -> None:
        self.enabled = settings.tcp_enabled
        self.server: asyncio.AbstractServer | None = None
        self.running = False
        self.bound_host: str | None = None

    def _process_frame(self, frame: bytes) -> dict:
        if len(frame) < 5:
            raise ValueError("Trame TCP trop courte (device_id + payload requis)")
        device_id = int.from_bytes(frame[:4], "big")
        payload = frame[4:]
        db = SessionLocal()
        try:
            device = device_service.get_device(db, device_id)
            if not device:
                raise PermissionError(f"Appareil TCP introuvable: {device_id}")
            created = measurement_service.ingest_raw_message(db, device, payload, protocol="TCP")
            return {"status": "ok", "device_id": device_id, "accepted_measurements": len(created)}
        finally:
            db.close()

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        framing = settings.tcp_framing
        try:
            while True:
                frame = await asyncio.wait_for(
                    read_framed_message(reader, framing, max_size=settings.tcp_max_frame_size),
                    timeout=15,
                )
                if frame is None:
                    break
                try:
                    result = await asyncio.to_thread(self._process_frame, frame)
                    writer.write((str(result) + "\n").encode("utf-8"))
                    await writer.drain()
                except (ValueError, PermissionError) as e:
                    logger.warning("TCP erreur %s: %s", peer, e)
                    writer.write((f"ERROR:{e}\n").encode("utf-8"))
                    await writer.drain()
                if framing == "raw":
                    break
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, FramingError, ConnectionResetError) as e:
            logger.warning("TCP connexion %s terminée: %s", peer, e)
        except Exception as e:
            logger.error("TCP erreur inattendue %s: %s", peer, e)
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def start(self) -> None:
        if not self.enabled:
            logger.info("TCP désactivé (TCP_ENABLED=false)")
            return
        try:
            self.server = await asyncio.start_server(self._handle_client, settings.tcp_host, settings.tcp_port)
            self.running = True
            addrs = ", ".join(str(sock.getsockname()) for sock in (self.server.sockets or []))
            self.bound_host = settings.tcp_host
            logger.info("Serveur TCP démarré sur %s (framing=%s)", addrs, settings.tcp_framing)
        except Exception as e:
            self.running = False
            logger.error("Impossible de démarrer le serveur TCP: %s", e)

    async def stop(self) -> None:
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            logger.info("Serveur TCP arrêté")
        self.running = False


tcp_manager = TCPManager()
