import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.app.core.config import settings
from backend.app.core.logging_config import setup_logging
from backend.app.db.database import Base, engine, SessionLocal
from backend.app.db.models import Device  # noqa: F401
from backend.app.api.routes import devices, ingestion, measurements, alerts, dashboard
from backend.app.services.mqtt_manager import mqtt_manager
from backend.app.services.coap_server import coap_manager
from backend.app.schemas.device import DeviceCreate
from backend.app.services import device_service

setup_logging()
logger = logging.getLogger(__name__)


def seed_demo_data() -> None:
    db = SessionLocal()
    try:
        existing = device_service.list_devices(db)
        if existing:
            return
        demo = [
            DeviceCreate(
                name="Capteur Température Bureau",
                device_type="temperature_sensor",
                protocol="MQTT",
                description="Capteur MQTT de température du bureau",
                mqtt_topic="iot/devices/1/telemetry",
                metadata_json={"location": "bureau", "metrics": ["temperature"]},
            ),
            DeviceCreate(
                name="Capteur Humidité Serre",
                device_type="humidity_sensor",
                protocol="HTTP",
                description="Capteur HTTP d'humidité de la serre",
                http_endpoint_hint="/api/v1/ingest/http/2",
                metadata_json={"location": "serre", "metrics": ["humidity", "temperature"]},
            ),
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
    Base.metadata.create_all(bind=engine)
    seed_demo_data()
    mqtt_manager.start()
    await coap_manager.start()
    logger.info("Application démarrée")
    yield
    await coap_manager.stop()
    mqtt_manager.stop()
    logger.info("Application arrêtée")


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list if settings.cors_origins_list else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_prefix = settings.api_prefix
app.include_router(devices.router, prefix=api_prefix)
app.include_router(ingestion.router, prefix=api_prefix)
app.include_router(measurements.router, prefix=api_prefix)
app.include_router(alerts.router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "mqtt": {"enabled": settings.mqtt_enabled, "connected": mqtt_manager.connected},
        "coap": {"enabled": settings.coap_enabled, "running": coap_manager.running},
    }


# Serve frontend
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/ui", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="ui")

    @app.get("/")
    def root():
        index = FRONTEND_DIR / "index.html"
        if index.exists():
            return FileResponse(str(index))
        return {"message": "Frontend non trouvé. Ouvrez /docs pour l'API."}
