# Plateforme IoT générique, multiprotocole et configurable

Prototype PFA. Centralise des appareils IoT hétérogènes et ingère des mesures via **MQTT, HTTP/REST, CoAP, TCP, UDP, WebSocket**. Normalise dans un modèle commun, stocke en SQLite, affiche dashboard/monitoring, déclenche alertes configurables.

## Fonctionnalités
- CRUD appareils (MQTT / HTTP / CoAP / TCP / UDP / WEBSOCKET) + config protocole.
- Formats de message par device: `json`, `binary`, `csv`, `key_value` + `mapping_spec` (JSON).
- Preview de mapping sans écriture DB: `POST /api/v1/message-preview`.
- Ingestion HTTP: `POST /api/v1/ingest/http/{device_id}` (corps JSON ou brut selon format).
- Ingestion MQTT: abonnement broker Mosquitto (`iot/devices/+/telemetry` + topics actifs).
- Ingestion CoAP: `coap://<host>:5683/iot/devices/{device_id}/telemetry` (POST/PUT).
- Ingestion TCP: serveur asyncio (framing `raw|newline|length_prefixed`), enveloppe `device_id` 4 octets big-endian + payload.
- Ingestion UDP: datagramme `device_id` 4 octets big-endian + payload.
- Ingestion WebSocket: `ws://<host>:8000/api/v1/ingest/ws/{device_id}` (texte/binaire, ACK JSON).
- Pipeline commun: decode -> mapping -> normalize -> store Measurement -> evaluate alerts.
- Alertes: règles simples et multi-conditions (`all`/`any`), snapshot déclencheur, ack/resolve, historique.
- Monitoring: multi-séries (device+métrique), types `line/bar/area/scatter`, axes Y séparés par unité.
- Migrations SQLite additives/idempotentes (`schema_migrations` + `PRAGMA user_version`), sans suppression DB.
- Simulateurs Python: HTTP, MQTT, CoAP, TCP, UDP, WebSocket.

## Stack
- Python 3.11+ (testé 3.12)
- FastAPI + Uvicorn, SQLAlchemy + SQLite
- Paho-MQTT, aiocoap, websockets
- Frontend: HTML/CSS/JS + Bootstrap 5 + Chart.js (CDN)

## Installation (Windows PowerShell)
```powershell
cd "C:\Users\scame\OneDrive\Desktop\S9\Projet PFA"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Lancement
```powershell
.venv\Scripts\Activate.ps1
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```
- UI: http://127.0.0.1:8000/ (ou `/ui/index.html`)
- API/health: http://127.0.0.1:8000/health
- Swagger: http://127.0.0.1:8000/docs

Au démarrage: migrations SQLite idempotentes + seed démo (si DB vide).

## Config réseau (LAN)
`.env` sépare bind vs advertise:
- `HTTP_BIND_HOST/HTTP_PORT/HTTP_ADVERTISE_HOST`
- `MQTT_HOST/MQTT_PORT/MQTT_ADVERTISE_HOST` (broker)
- `COAP_HOST/COAP_PORT/COAP_ADVERTISE_HOST` (+ `COAP_ALLOW_LOOPBACK_FALLBACK=false` par défaut)
- `TCP_ENABLED/TCP_HOST/TCP_PORT/TCP_ADVERTISE_HOST/TCP_FRAMING`
- `UDP_ENABLED/UDP_HOST/UDP_PORT/UDP_ADVERTISE_HOST`
- `WEBSOCKET_ENABLED/WEBSOCKET_ADVERTISE_HOST/WEBSOCKET_ALLOWED_ORIGINS`

Pour exposition LAN: binder en `0.0.0.0` (HTTP/TCP/UDP/CoAP selon besoin), garder advertise = IP LAN.

## Simulateurs
```powershell
# HTTP
python simulators/http_device.py --host 127.0.0.1 --port 8000 --device-id 2 --mode fixed --metric temperature --value 25.4 --unit C --count 1

# MQTT (broker Mosquitto requis)
python simulators/mqtt_device.py --host 127.0.0.1 --port 1883 --topic iot/devices/1/telemetry --mode fixed --metric temperature --value 26.5 --count 1

# CoAP
python simulators/coap_device.py --host 127.0.0.1 --port 5683 --device-id 3 --mode fixed --metric co2 --value 900 --count 1

# TCP (TCP_ENABLED=true)
python simulators/tcp_device.py --host 127.0.0.1 --port 9000 --device-id 4 --framing length_prefixed --metric-key speed --value 12

# UDP (UDP_ENABLED=true)
python simulators/udp_device.py --host 127.0.0.1 --port 9001 --device-id 5 --metric-key speed --value 33

# WebSocket
python simulators/websocket_device.py --url ws://127.0.0.1:8000/api/v1/ingest/ws/6 --metric-key speed --value 55
```

## Mapping / preview (exemples)
JSON mapping:
```json
{"version":1,"mode":"single","fields":{"metric":"/sensor/name","value":"/sensor/reading","unit":"/sensor/unit","timestamp":"/time"}}
```
Binary mapping:
```json
{"version":1,"mode":"single","binary":{"byte_order":"big","length":6,"fields":[{"name":"timestamp","offset":0,"type":"uint32"},{"name":"speed","offset":4,"type":"uint16","scale":0.1}]},"constants":{"metric":"vehicle_speed","unit":"km/h"},"fields":{"value":"speed","timestamp":"timestamp"},"timestamp_encoding":"unix_seconds"}
```

## Routes principales
- `GET /health`
- `GET/POST/PUT/DELETE /api/v1/devices`, `GET /api/v1/devices/{id}/metrics`
- `POST /api/v1/message-preview`
- `POST /api/v1/ingest/http/{device_id}`
- `WS /api/v1/ingest/ws/{device_id}`
- `GET /api/v1/measurements`, `GET /api/v1/measurements/latest`, `POST /api/v1/measurements/series`
- `GET/POST/PUT/DELETE /api/v1/alert-rules`
- `GET /api/v1/alerts`, `GET /api/v1/alerts/{id}`, `PATCH /api/v1/alerts/{id}/acknowledge`, `PATCH /api/v1/alerts/{id}/resolve`
- `GET /api/v1/dashboard/summary`

## Vérifications
Voir `docs/manual-checks.md`. Pas de tests automatisés.
Minimum: `python -m compileall -q backend simulators scripts` + smoke `/health`, CRUD device, preview JSON, ingest JSON/binary/CSV/key_value, MQTT/CoAP/TCP/UDP/WS, alerte simple+multi ack/resolve, monitoring multi-séries.

## Limites
- Authentification des utilisateurs et droits de lecture par appareil. Voir [la configuration des comptes](docs/authentication.md).
- Pas DTLS CoAP / pas TLS MQTT forcé.
- WebSocket sans auth forte (contrôle origine basique).
- Evaluation alertes sur ingestion (pas job périodique de fraîcheur).
- Pas de tests automatisés; charge non évaluée.
