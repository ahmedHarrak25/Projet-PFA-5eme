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
    parser.add_argument("--resource", default=os.getenv("COAP_RESOURCE", ""))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    args = parser.parse_args()

    resource = args.resource.strip() or f"/iot/devices/{args.device_id}/telemetry"
    if not resource.startswith("/"):
        resource = "/" + resource
    uri = f"coap://{args.host}:{args.port}{resource}"

    context = await Context.create_client_context()
    print(f"[CoAP simulator] POST -> {uri} every {args.interval}s (Ctrl+C to stop)")
    try:
        while True:
            payload = {
                "co2": round(random.uniform(400, 1200), 2),
                "temperature": round(random.uniform(19, 30), 2),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            req = Message(code=Code.POST, uri=uri, payload=json.dumps(payload).encode("utf-8"))
            req.opt.content_format = 50  # application/json
            try:
                resp = await context.request(req).response
                body = resp.payload.decode("utf-8", errors="replace") if resp.payload else ""
                print(f"[{resp.code}] {body}")
            except Exception as e:
                print(f"[ERROR] {e}")
            await asyncio.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nArrêt du simulateur CoAP.")
    finally:
        await context.shutdown()


if __name__ == "__main__":
    asyncio.run(run())
