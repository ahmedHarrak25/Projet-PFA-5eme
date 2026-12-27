# =============================================================================
# coap_device.py — Faux capteur CoAP (simulateur)
# -----------------------------------------------------------------------------
# Envoie des requêtes CoAP POST au serveur CoAP du backend.
# Exemples:
#   python simulators/coap_device.py --device-id 3
#   python simulators/coap_device.py --host 192.168.1.20 --port 5683 --device-id 3 --mode fixed --metric co2 --value 900 --unit ppm
# =============================================================================

import argparse
import asyncio
import json
import os
import random
from datetime import datetime, timezone

from aiocoap import Context, Message
from aiocoap.numbers.codes import Code


def build_payload(args):
    ts = datetime.now(timezone.utc).isoformat()
    if args.payload:
        return args.payload.encode("utf-8")
    if args.format == "json":
        if args.mode == "fixed":
            payload = {args.metric: args.value, "timestamp": ts}
        else:
            payload = {
                "co2": round(random.uniform(400, 1200), 2),
                "temperature": round(random.uniform(19, 30), 2),
                "timestamp": ts,
            }
        return json.dumps(payload).encode("utf-8")
    if args.format == "csv":
        val = args.value if args.mode == "fixed" else round(random.uniform(400, 1200), 2)
        metric = args.metric if args.mode == "fixed" else "co2"
        return f"metric,value,unit,ts\n{metric},{val},{args.unit or ''},{ts}".encode("utf-8")
    if args.format == "key_value":
        val = args.value if args.mode == "fixed" else round(random.uniform(400, 1200), 2)
        metric = args.metric if args.mode == "fixed" else "co2"
        return f"metric={metric}&value={val}&unit={args.unit or ''}&ts={ts}".encode("utf-8")
    raise SystemExit(f"Format non supporté: {args.format}")


async def run():
    parser = argparse.ArgumentParser(description="Simulateur d'appareil CoAP")
    parser.add_argument("--host", default=os.getenv("COAP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("COAP_PORT", "5683")))
    parser.add_argument("--device-id", type=int, default=int(os.getenv("IOT_DEVICE_ID", "3")))
    parser.add_argument("--resource", default=os.getenv("COAP_RESOURCE", ""))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    parser.add_argument("--count", type=int, default=0)
    parser.add_argument("--mode", choices=["random", "fixed"], default="random")
    parser.add_argument("--format", choices=["json", "csv", "key_value"], default="json")
    parser.add_argument("--metric", default="co2")
    parser.add_argument("--value", type=float, default=900.0)
    parser.add_argument("--unit", default="")
    parser.add_argument("--payload", default="", help="Payload brut (override)")
    args = parser.parse_args()

    resource = args.resource.strip() or f"/iot/devices/{args.device_id}/telemetry"
    if not resource.startswith("/"):
        resource = "/" + resource
    uri = f"coap://{args.host}:{args.port}{resource}"

    context = await Context.create_client_context()
    print(f"[CoAP simulator] POST -> {uri} every {args.interval}s (Ctrl+C to stop)")
    i = 0
    try:
        while True:
            payload = build_payload(args)
            req = Message(code=Code.POST, uri=uri, payload=payload)
            req.opt.content_format = 60 if args.format != "json" else 50
            try:
                resp = await context.request(req).response
                body = resp.payload.decode("utf-8", errors="replace") if resp.payload else ""
                print(f"[{resp.code}] {body}")
            except Exception as e:
                print(f"[ERROR] {e}")
            i += 1
            if args.count and i >= args.count:
                break
            await asyncio.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nArrêt du simulateur CoAP.")
    finally:
        await context.shutdown()


if __name__ == "__main__":
    asyncio.run(run())
