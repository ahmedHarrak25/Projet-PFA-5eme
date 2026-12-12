# =============================================================================
# mqtt_device.py — Faux capteur MQTT (simulateur)
# -----------------------------------------------------------------------------
# Toutes les X secondes, il invente une température et la PUBLIE sur un topic
# du broker MQTT (Mosquitto). Le backend, abonné à ce topic, la reçoit.
# Le simulateur ne parle jamais directement au backend : tout passe par le broker.
# Lancement : python simulators/mqtt_device.py --topic iot/devices/1/telemetry
# Arrêt : Ctrl+C   (le broker Mosquitto doit être démarré)
# =============================================================================

import argparse
import json
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


def main():
    parser = argparse.ArgumentParser(description="Simulateur d'appareil MQTT")
    parser.add_argument("--host", default=os.getenv("MQTT_HOST", "127.0.0.1"))  # adresse du broker
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    parser.add_argument("--topic", default=os.getenv("MQTT_TOPIC", "iot/devices/1/telemetry"))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    args = parser.parse_args()

    # Chaque client MQTT doit avoir un nom unique auprès du broker -> numéro aléatoire
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-mqtt-{random.randint(1000,9999)}")
    client.connect(args.host, args.port, 60)
    client.loop_start()  # thread réseau en arrière-plan
    print(f"[MQTT simulator] publish -> {args.host}:{args.port} topic={args.topic} every {args.interval}s (Ctrl+C to stop)")
    try:
        while True:
            payload = {
                "temperature": round(random.uniform(18, 35), 2),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            msg = json.dumps(payload)
            # qos=0 : "au plus une fois" — envoi simple, sans accusé de réception
            result = client.publish(args.topic, msg, qos=0)
            status = result.rc if hasattr(result, "rc") else "ok"  # rc=0 : publication acceptée
            print(f"[PUB] topic={args.topic} payload={msg} rc={status}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nArrêt du simulateur MQTT.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
