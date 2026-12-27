# =============================================================================
# mqtt_device.py — Faux capteur MQTT (simulateur)
# -----------------------------------------------------------------------------
# Publie des messages sur un topic MQTT (broker Mosquitto).
# Exemples:
#   python simulators/mqtt_device.py --topic iot/devices/1/telemetry
#   python simulators/mqtt_device.py --host 192.168.1.10 --port 1883 --topic iot/devices/1/telemetry --mode fixed --metric temperature --value 25.4
# =============================================================================

import argparse
import json
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


def build_payload(args):
    ts = datetime.now(timezone.utc).isoformat()
    if args.payload:
        return args.payload
    if args.format == "json":
        if args.mode == "fixed":
            payload = {"metric": args.metric, "value": args.value, "unit": args.unit or None, "timestamp": ts}
            if not args.unit:
                payload = {args.metric: args.value, "timestamp": ts}
        else:
            payload = {"temperature": round(random.uniform(18, 35), 2), "timestamp": ts}
        return json.dumps(payload)
    if args.format == "csv":
        val = args.value if args.mode == "fixed" else round(random.uniform(18, 35), 2)
        metric = args.metric if args.mode == "fixed" else "temperature"
        return f"metric,value,unit,ts\n{metric},{val},{args.unit or ''},{ts}"
    if args.format == "key_value":
        val = args.value if args.mode == "fixed" else round(random.uniform(18, 35), 2)
        metric = args.metric if args.mode == "fixed" else "temperature"
        return f"metric={metric}&value={val}&unit={args.unit or ''}&ts={ts}"
    raise SystemExit(f"Format non supporté: {args.format}")


def main():
    parser = argparse.ArgumentParser(description="Simulateur d'appareil MQTT")
    parser.add_argument("--host", default=os.getenv("MQTT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    parser.add_argument("--topic", default=os.getenv("MQTT_TOPIC", "iot/devices/1/telemetry"))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    parser.add_argument("--count", type=int, default=0)
    parser.add_argument("--mode", choices=["random", "fixed"], default="random")
    parser.add_argument("--format", choices=["json", "csv", "key_value"], default="json")
    parser.add_argument("--metric", default="temperature")
    parser.add_argument("--value", type=float, default=25.0)
    parser.add_argument("--unit", default="")
    parser.add_argument("--payload", default="", help="Payload brut (override)")
    args = parser.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-mqtt-{random.randint(1000,9999)}")
    client.connect(args.host, args.port, 60)
    client.loop_start()
    print(f"[MQTT simulator] publish -> {args.host}:{args.port} topic={args.topic} every {args.interval}s (Ctrl+C to stop)")
    i = 0
    try:
        while True:
            msg = build_payload(args)
            result = client.publish(args.topic, msg, qos=0)
            status = result.rc if hasattr(result, "rc") else "ok"
            print(f"[PUB] topic={args.topic} payload={msg} rc={status}")
            i += 1
            if args.count and i >= args.count:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nArrêt du simulateur MQTT.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
