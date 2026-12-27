# Vérifications manuelles (obligatoires)

Pas de tests automatisés. Résultats ci-dessous = vérifications réellement exécutées dans cet environnement (smoke local) + checks LAN à exécuter sur le réseau cible.

## 0) Compilation / imports
Commande:
```powershell
$env:PYTHONIOENCODING='utf-8'
python -m compileall -q backend simulators scripts
```
Résultat observé: **PASS** (`COMPILEALL_OK`).

## 1) Démarrage backend / health / DB
- Migration script:
  - `python scripts/migrate_db.py --db sqlite:///./data/iot_platform.db --dry-run` -> **PASS** (DB déjà en v2, aucune modif).
  - Smoke sur copie de DB legacy synthétique -> **PASS** (v1->v2, données conservées).
- Démarrage app (smoke local, TestClient/FastAPI lifespan) -> **PASS**.
- `/health` local sur DB réelle (uvicorn port 8011) -> **PASS** (`status=ok`, devices existants retournés). Note: CoAP bind port 5683 en conflit sur la machine (`10048`) = environnement, pas régression code.

## 2) Tranche 2 — formats/mapping/preview/ingestion
Smoke TestClient (`DATABASE_URL` temporaire, MQTT/CoAP off): **PASS**
- Création device JSON avec mapping -> 201.
- `POST /api/v1/message-preview` JSON mapping -> `ok=true`, record normalisé.
- `POST /api/v1/ingest/http/{id}` JSON mappé -> mesure stockée.
- Preview/ingest invalid value -> rejeté (422 / ok=false).
- Binary mapping (hex sample + octets bruts HTTP) preview+ingest -> **PASS**.
- CSV mapping preview+ingest -> **PASS**.
- key_value mapping preview+ingest -> **PASS**.
- JSON legacy (device seed, sans mapping) -> **PASS**.

## 3) Tranche 5 — TCP/UDP
Smoke asyncio local (ports 19000/19001, DB temporaire): **PASS**
- TCP length-prefixed (`[4B device_id][payload JSON]`) -> ACK `status=ok`, mesure stockée.
- UDP datagramme (`[4B device_id][payload JSON]`) -> mesure stockée.
- Note: warning fermeture client TCP après ACK observé (non bloquant pour ingestion).

## 4) Tranche 6 — WebSocket
Smoke TestClient websocket (`/api/v1/ingest/ws/{id}`): **PASS**
- Envoi JSON texte -> ACK JSON `accepted_measurements=1`.
- Mesure stockée en DB.

## 5) Tranche 7 — Alertes multi-capteurs
Smoke TestClient: **PASS**
- Règle `all` sur 2 devices/métriques (`vehicle_speed <= 0.5` AND `fuel_consumption > 1.0`, `max_age_seconds=30`).
- Ingestion speed=0.2 puis fuel=2.4 -> alerte active créée avec `trigger_snapshot`.
- Ingestion speed=20 -> alerte résolue.

## 6) Tranche 9 — Monitoring multi-séries
Smoke TestClient: **PASS**
- `GET /api/v1/devices/{id}/metrics` -> retourne métriques connues.
- `POST /api/v1/measurements/series` -> retourne 2 séries avec points/unités.

## 7) À vérifier manuellement (réseau réel / UI navigateur)
Non exécuté ici (à faire sur poste LAN):
- UI `/ui` : CRUD devices, preview mapping, page Règles/Alertes, monitoring multi-séries (line/bar/area/scatter), auto-refresh.
- MQTT réel avec Mosquitto + `simulators/mqtt_device.py`.
- CoAP réel sur port libre + `simulators/coap_device.py`.
- TCP/UDP réels avec `TCP_ENABLED=true` / `UDP_ENABLED=true` + simulateurs.
- WS réel via navigateur/simulateur `websockets`.
- 2 machines LAN (backend + device) avec bind `0.0.0.0` et IP advertise.

## 8) Commandes utiles (reproductibles)
```powershell
# backend
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000

# simulateurs
python simulators/http_device.py --host 127.0.0.1 --port 8000 --device-id 2 --count 1
python simulators/mqtt_device.py --host 127.0.0.1 --port 1883 --topic iot/devices/1/telemetry --count 1
python simulators/coap_device.py --host 127.0.0.1 --port 5683 --device-id 3 --count 1
python simulators/tcp_device.py --host 127.0.0.1 --port 9000 --device-id <id> --count 1
python simulators/udp_device.py --host 127.0.0.1 --port 9001 --device-id <id> --count 1
python simulators/websocket_device.py --url ws://127.0.0.1:8000/api/v1/ingest/ws/<id> --count 1
```
