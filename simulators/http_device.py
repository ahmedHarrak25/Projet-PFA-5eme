# =============================================================================
# http_device.py — Faux capteur HTTP (simulateur)
# -----------------------------------------------------------------------------
# Envoie des mesures au backend via POST HTTP.
# Exemples:
#   python simulators/http_device.py --url http://127.0.0.1:8000/api/v1/ingest/http/2
#   python simulators/http_device.py --host 192.168.1.20 --port 8000 --device-id 2 --mode fixed --metric temperature --value 25.4 --unit C
# =============================================================================

import argparse
import json
import os
import random
import time
from datetime import datetime, timezone
import urllib.request


def build_payload(args):
    ts = datetime.now(timezone.utc).isoformat()
    if args.payload:
        return args.payload.encode("utf-8"), {"Content-Type": args.content_type or "application/json"}
    if args.format == "json":
        if args.mode == "fixed":
            payload = {args.metric: args.value}
        else:
            payload = {
                "temperature": round(random.uniform(18, 32), 2),
                "humidity": round(random.uniform(35, 75), 2),
            }
        if args.unit and args.mode == "fixed":
            # keep simple canonical shape if user wants; default is legacy-compatible
            payload = {"metric": args.metric, "value": args.value, "unit": args.unit, "timestamp": ts}
        elif "timestamp" not in payload:
            payload["timestamp"] = ts
        return json.dumps(payload).encode("utf-8"), {"Content-Type": "application/json"}
    if args.format == "csv":
        if args.mode == "fixed":
            line = f"metric,value,unit,ts\n{args.metric},{args.value},{args.unit or ''},{ts}\n"
        else:
            line = f"metric,value,unit,ts\ntemperature,{round(random.uniform(18,32),2)},C,{ts}\n"
        return line.encode("utf-8"), {"Content-Type": "text/csv"}
    if args.format == "key_value":
        val = args.value if args.mode == "fixed" else round(random.uniform(18, 32), 2)
        metric = args.metric if args.mode == "fixed" else "temperature"
        body = f"metric={metric}&value={val}&unit={args.unit or 'C'}&ts={ts}"
        return body.encode("utf-8"), {"Content-Type": "text/plain"}
    raise SystemExit(f"Format non supporté: {args.format}")


def main():
    parser = argparse.ArgumentParser(description="Simulateur d'appareil HTTP")
    parser.add_argument("--url", default=os.getenv("IOT_HTTP_URL", ""))
    parser.add_argument("--host", default=os.getenv("IOT_HTTP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("IOT_HTTP_PORT", "8000")))
    parser.add_argument("--device-id", type=int, default=int(os.getenv("IOT_DEVICE_ID", "2")))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    parser.add_argument("--count", type=int, default=0, help="0 = infini")
    parser.add_argument("--mode", choices=["random", "fixed"], default="random")
    parser.add_argument("--format", choices=["json", "csv", "key_value"], default="json")
    parser.add_argument("--metric", default="temperature")
    parser.add_argument("--value", type=float, default=25.0)
    parser.add_argument("--unit", default="")
    parser.add_argument("--payload", default="", help="Payload brut (override)")
    parser.add_argument("--content-type", default="")
    args = parser.parse_args()

    url = args.url or f"http://{args.host}:{args.port}/api/v1/ingest/http/{args.device_id}"
    url = url.replace("{id}", str(args.device_id))

    print(f"[HTTP simulator] POST -> {url} every {args.interval}s (Ctrl+C to stop)")
    i = 0
    while True:
        data, headers = build_payload(args)
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8")
                print(f"[OK {resp.status}] {body}")
        except Exception as e:
            print(f"[ERROR] {e}")
        i += 1
        if args.count and i >= args.count:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrêt du simulateur HTTP.")
