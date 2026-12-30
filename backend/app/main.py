# =============================================================================
# main.py — Point d'entrée de l'application
# -----------------------------------------------------------------------------
# C'est ce fichier que lance la commande :  uvicorn backend.app.main:app --reload
# Il assemble toutes les pièces :
#   1. crée la base de données et les appareils de démonstration ;
#   2. démarre le client MQTT et le serveur CoAP ;
#   3. branche les routes de l'API REST (/api/v1/...) ;
#   4. sert les pages web du frontend (/ui/...).
# =============================================================================

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.app.core.config import settings
from backend.app.core.logging_config import setup_logging
from backend.app.db.database import Base, engine, SessionLocal
from backend.app.db.models import Device  # noqa: F401  (import nécessaire pour que la table soit connue)
from backend.app.db.migrations import run_migrations_safe
from backend.app.api.routes import devices, ingestion, measurements, alerts, dashboard, message_preview, websocket_ingestion, auth
from backend.app.services.auth_service import admin_user
from backend.app.services.mqtt_manager import mqtt_manager
from backend.app.services.coap_server import coap_manager
from backend.app.services.tcp_server import tcp_manager
from backend.app.services.udp_server import udp_manager
from backend.app.schemas.device import DeviceCreate
from backend.app.services import device_service

setup_logging()
logger = logging.getLogger(__name__)


def seed_demo_data() -> None:
    """Crée 3 appareils de démonstration (un par protocole) si la base est vide.

    "Seed" = données de départ. Si des appareils existent déjà, on ne fait rien :
    on peut donc redémarrer l'application sans créer de doublons.
    """
    db = SessionLocal()
    try:
        existing = device_service.list_devices(db)
        if existing:
            return
        demo = [
            # Appareil n°1 : capteur MQTT (il publie sur le topic iot/devices/1/telemetry)
            DeviceCreate(
                name="Capteur Température Bureau",
                device_type="temperature_sensor",
                protocol="MQTT",
                description="Capteur MQTT de température du bureau",
                mqtt_topic="iot/devices/1/telemetry",
                metadata_json={"location": "bureau", "metrics": ["temperature"]},
            ),
            # Appareil n°2 : capteur HTTP (il fait des POST sur /api/v1/ingest/http/2)
            DeviceCreate(
                name="Capteur Humidité Serre",
                device_type="humidity_sensor",
                protocol="HTTP",
                description="Capteur HTTP d'humidité de la serre",
                http_endpoint_hint="/api/v1/ingest/http/2",
                metadata_json={"location": "serre", "metrics": ["humidity", "temperature"]},
            ),
            # Appareil n°3 : capteur CoAP (il envoie sur coap://.../iot/devices/3/telemetry)
            DeviceCreate(
                name="Capteur CO2 Bureau",
                device_type="co2_sensor",
                protocol="COAP",
                description="Capteur CoAP de CO2 du bureau",
                coap_resource="/iot/devices/3/telemetry",
                metadata_json={"location": "bureau", "metrics": ["co2", "temperature"]},
            ),
        ]
        for d in demo:
            created = device_service.create_device(db, d)
            logger.info("Seed device créé: #%s %s (%s)", created.id, created.name, created.protocol)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Cycle de vie : le code AVANT `yield` s'exécute au démarrage,
    le code APRÈS `yield` s'exécute à l'arrêt (Ctrl+C)."""
    # --- Démarrage ---
    Base.metadata.create_all(bind=engine)  # crée les tables si elles n'existent pas
    migration_report = run_migrations_safe(engine)
    logger.info("Schema DB: v%s -> v%s (applied=%s)", migration_report.current_version, migration_report.target_version, migration_report.applied)
    seed_demo_data()
    mqtt_manager.start()        # MQTT : se connecte au broker (en arrière-plan)
    await coap_manager.start()  # CoAP : ouvre le port UDP 5683
    await tcp_manager.start()
    await udp_manager.start()
    logger.info("Application démarrée")
    yield
    # --- Arrêt (dans l'ordre inverse) ---
    await udp_manager.stop()
    await tcp_manager.stop()
    await coap_manager.stop()
    mqtt_manager.stop()
    logger.info("Application arrêtée")


app = FastAPI(title=settings.app_name, lifespan=lifespan)

# CORS : règle de sécurité des navigateurs. On liste les sites web autorisés
# à appeler cette API depuis une page web.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list if settings.cors_origins_list else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Branchement des routes de l'API, toutes préfixées par /api/v1
api_prefix = settings.api_prefix
app.include_router(auth.router, prefix=api_prefix)
app.include_router(devices.router, prefix=api_prefix, dependencies=[Depends(admin_user)])
app.include_router(ingestion.router, prefix=api_prefix)     # /api/v1/ingest/http/{id}
app.include_router(message_preview.router, prefix=api_prefix, dependencies=[Depends(admin_user)])
app.include_router(measurements.router, prefix=api_prefix)  # /api/v1/measurements
app.include_router(alerts.router, prefix=api_prefix, dependencies=[Depends(admin_user)])
app.include_router(dashboard.router, prefix=api_prefix, dependencies=[Depends(admin_user)])
app.include_router(websocket_ingestion.router, prefix=api_prefix)  # WS /api/v1/ingest/ws/{device_id}


@app.get("/health")
def health():
    """État de santé : le backend répond-il ? MQTT est-il connecté ? CoAP tourne-t-il ?
    Utilisé par le badge vert/rouge en haut de chaque page web."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "http": {
            "bind_host": settings.http_bind_host,
            "port": settings.http_port,
            "advertise_host": settings.http_advertise_host,
        },
        "mqtt": {
            "enabled": settings.mqtt_enabled,
            "connected": mqtt_manager.connected,
            "host": settings.mqtt_host,
            "port": settings.mqtt_port,
            "advertise_host": settings.mqtt_advertise_host,
        },
        "coap": {
            "enabled": settings.coap_enabled,
            "running": coap_manager.running,
            "bind_host": settings.coap_host,
            "bound_host": getattr(coap_manager, "bound_host", None),
            "port": settings.coap_port,
            "advertise_host": settings.coap_advertise_host,
            "allow_loopback_fallback": settings.coap_allow_loopback_fallback,
        },
        "tcp": {"enabled": settings.tcp_enabled, "running": tcp_manager.running, "bind_host": settings.tcp_host, "port": settings.tcp_port, "advertise_host": settings.tcp_advertise_host, "framing": settings.tcp_framing},
        "udp": {"enabled": settings.udp_enabled, "running": udp_manager.running, "bind_host": settings.udp_host, "port": settings.udp_port, "advertise_host": settings.udp_advertise_host},
        "websocket": {"enabled": settings.websocket_enabled, "advertise_host": settings.websocket_advertise_host, "path": "/api/v1/ingest/ws/{device_id}"},
    }


# Le backend sert aussi les pages web (dossier frontend/) sous l'adresse /ui.
# Avantage : pages et API sur la même adresse -> pas de problème de CORS.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/ui", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="ui")

    @app.get("/")
    def root():
        """L'adresse racine http://127.0.0.1:8000/ affiche directement le dashboard."""
        index = FRONTEND_DIR / "index.html"
        if index.exists():
            return FileResponse(str(index))
        return {"message": "Frontend non trouvé. Ouvrez /docs pour l'API."}
