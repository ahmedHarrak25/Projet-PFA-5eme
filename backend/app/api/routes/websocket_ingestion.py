from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.core.config import settings
from backend.app.db.database import SessionLocal
from backend.app.services import device_service, measurement_service

router = APIRouter()


def _process(device_id: int, raw: bytes | str) -> dict:
    db = SessionLocal()
    try:
        device = device_service.get_device(db, device_id)
        if not device:
            raise PermissionError("Appareil introuvable")
        created = measurement_service.ingest_raw_message(db, device, raw, protocol="WEBSOCKET")
        return {"status": "ok", "device_id": device_id, "accepted_measurements": len(created), "measurement_ids": [m.id for m in created]}
    finally:
        db.close()


@router.websocket("/ingest/ws/{device_id}")
async def websocket_ingest(websocket: WebSocket, device_id: int):
    # Basic origin control
    origin = websocket.headers.get("origin")
    allowed = [o.strip() for o in (settings.websocket_allowed_origins or "").split(",") if o.strip()]
    if allowed and origin not in allowed:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    try:
        while True:
            msg = await websocket.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if "text" in msg and msg["text"] is not None:
                raw = msg["text"]
            elif "bytes" in msg and msg["bytes"] is not None:
                raw = msg["bytes"]
            else:
                continue
            if isinstance(raw, (str, bytes)) and len(raw) > 65536:
                await websocket.send_text(json.dumps({"status": "error", "error": "Payload trop grand"}))
                continue
            try:
                result = await asyncio.to_thread(_process, device_id, raw)
                await websocket.send_text(json.dumps(result))
            except (ValueError, PermissionError) as e:
                await websocket.send_text(json.dumps({"status": "error", "error": str(e)}))
            except Exception as e:
                await websocket.send_text(json.dumps({"status": "error", "error": "Erreur interne"}))
    except WebSocketDisconnect:
        return
