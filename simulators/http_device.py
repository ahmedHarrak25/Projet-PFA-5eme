# =============================================================================
# http_device.py — Faux capteur HTTP (simulateur)
# -----------------------------------------------------------------------------
# Remplace un vrai capteur : toutes les X secondes, il invente des valeurs de
# température et d'humidité et les envoie au backend par une requête HTTP POST.
# Lancement : python simulators/http_device.py --url http://127.0.0.1:8000/api/v1/ingest/http/2
# Arrêt : Ctrl+C
# Utilise uniquement la bibliothèque standard de Python (urllib), rien à installer.
# =============================================================================

import argparse
import json
import os
import random
import time
from datetime import datetime, timezone

import urllib.request


def main():
    # Lecture des options de la ligne de commande (avec valeurs par défaut)
    parser = argparse.ArgumentParser(description="Simulateur d'appareil HTTP")
    parser.add_argument("--url", default=os.getenv("IOT_HTTP_URL", "http://127.0.0.1:8000/api/v1/ingest/http/2"))
    parser.add_argument("--interval", type=float, default=float(os.getenv("IOT_INTERVAL", "5")))
    parser.add_argument("--device-id", type=int, default=int(os.getenv("IOT_DEVICE_ID", "2")))
    args = parser.parse_args()

    url = args.url
    # if url contains {id} placeholder
    # (--device-id n'est utilisé que si l'URL contient "{id}")
    url = url.replace("{id}", str(args.device_id))
    if "/ingest/http/" in url and url.rstrip("/").split("/")[-1] != str(args.device_id):
        # allow explicit url override
        pass

    print(f"[HTTP simulator] POST -> {url} every {args.interval}s (Ctrl+C to stop)")
    while True:
        # Valeurs aléatoires mais réalistes + date actuelle en UTC
        payload = {
            "temperature": round(random.uniform(18, 32), 2),
            "humidity": round(random.uniform(35, 75), 2),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        data = json.dumps(payload).encode("utf-8")  # dictionnaire -> texte JSON -> octets
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8")
                print(f"[OK {resp.status}] {body}")  # réponse du backend
        except Exception as e:
            print(f"[ERROR] {e}")  # backend éteint, appareil inconnu, etc.
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrêt du simulateur HTTP.")
