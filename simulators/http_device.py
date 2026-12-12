import argparse
import json
import os
import random
import time
from datetime import datetime, timezone

import urllib.request


def main():
    parser = argparse.ArgumentParser(description="Simulateur d'appareil HTTP")
    parser.add_argument("--url", default=os.getenv("IOT_HTTP_URL", "http://127.0.0.1:8000/api/v1/ingest/http/2"))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    parser.add_argument("--device-id", type=int, default=int(os.getenv("IOT_DEVICE_ID", "2")))
    args = parser.parse_args()

    url = args.url
    # if url contains {id} placeholder
    url = url.replace("{id}", str(args.device_id))
    if "/ingest/http/" in url and url.rstrip("/").split("/")[-1] != str(args.device_id):
        # allow explicit url override
        pass

    print(f"[HTTP simulator] POST -> {url} every {args.interval}s (Ctrl+C to stop)")
    while True:
        payload = {
            "temperature": round(random.uniform(18, 32), 2),
            "humidity": round(random.uniform(35, 75), 2),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8")
                print(f"[OK {resp.status}] {body}")
        except Exception as e:
            print(f"[ERROR] {e}")
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrêt du simulateur HTTP.")
