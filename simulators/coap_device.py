# =============================================================================
# coap_device.py — Faux capteur CoAP (simulateur)
# -----------------------------------------------------------------------------
# Toutes les X secondes, il invente des valeurs de CO2 et de température et les
# envoie par une requête CoAP POST au serveur CoAP intégré au backend.
# Lancement : python simulators/coap_device.py --device-id 3
#   -> envoie vers coap://127.0.0.1:5683/iot/devices/3/telemetry
# Arrêt : Ctrl+C
# Le code est "asynchrone" (async/await) car c'est ainsi que fonctionne aiocoap.
# =============================================================================

import argparse
import asyncio
import json
import os
import random
from datetime import datetime, timezone

from aiocoap import Context, Message
from aiocoap.numbers.codes import Code


async def run():
    parser = argparse.ArgumentParser(description="Simulateur d'appareil CoAP")
    parser.add_argument("--host", default=os.getenv("COAP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("COAP_PORT", "5683")))
    parser.add_argument("--device-id", type=int, default=int(os.getenv("IOT_DEVICE_ID", "3")))
    parser.add_argument("--resource", default=os.getenv("COAP_RESOURCE", ""))  # chemin personnalisé (facultatif)
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    args = parser.parse_args()

    # Sans --resource, on utilise le chemin standard /iot/devices/{id}/telemetry
    resource = args.resource.strip() or f"/iot/devices/{args.device_id}/telemetry"
    if not resource.startswith("/"):
        resource = "/" + resource
    uri = f"coap://{args.host}:{args.port}{resource}"

    context = await Context.create_client_context()  # le "client" CoAP
    print(f"[CoAP simulator] POST -> {uri} every {args.interval}s (Ctrl+C to stop)")
    try:
        while True:
            payload = {
                "co2": round(random.uniform(400, 1200), 2),  # en ppm (parties par million)
                "temperature": round(random.uniform(19, 30), 2),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            req = Message(code=Code.POST, uri=uri, payload=json.dumps(payload).encode("utf-8"))
            req.opt.content_format = 50  # 50 = code CoAP officiel pour "application/json"
            try:
                # On envoie et on attend la réponse du serveur (ex : 2.01 Created)
                resp = await context.request(req).response
                body = resp.payload.decode("utf-8", errors="replace") if resp.payload else ""
                print(f"[{resp.code}] {body}")
            except Exception as e:
                print(f"[ERROR] {e}")  # serveur injoignable, délai dépassé...
            await asyncio.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nArrêt du simulateur CoAP.")
    finally:
        await context.shutdown()


if __name__ == "__main__":
    asyncio.run(run())
