"""Seed demo data (idempotent).
Run: python -m scripts.seed

Crée les 3 appareils de démonstration (MQTT, HTTP, CoAP) si la base est vide.
"Idempotent" = on peut le lancer plusieurs fois sans créer de doublons :
s'il y a déjà des appareils, le script ne fait rien.
(Le backend fait la même chose automatiquement au démarrage, voir main.py.)
"""
from backend.app.db.database import Base, engine, SessionLocal
from backend.app.services import device_service
from backend.app.schemas.device import DeviceCreate


def main():
    Base.metadata.create_all(bind=engine)  # crée les tables si besoin
    db = SessionLocal()
    try:
        if device_service.list_devices(db):
            print("Seed déjà présent (aucune action).")
            return
        demo = [
            DeviceCreate(name="Capteur Température Bureau", device_type="temperature_sensor", protocol="MQTT", description="Capteur MQTT", mqtt_topic="iot/devices/1/telemetry"),
            DeviceCreate(name="Capteur Humidité Serre", device_type="humidity_sensor", protocol="HTTP", description="Capteur HTTP", http_endpoint_hint="/api/v1/ingest/http/2"),
            DeviceCreate(name="Capteur CO2 Bureau", device_type="co2_sensor", protocol="COAP", description="Capteur CoAP", coap_resource="/iot/devices/3/telemetry"),
        ]
        for d in demo:
            created = device_service.create_device(db, d)
            print(f"Créé: #{created.id} {created.name} ({created.protocol})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
