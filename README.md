# Plateforme IoT générique, multiprotocole et configurable

Prototype PFA réalisé par l'agent IA. La plateforme centralise des appareils IoT hétérogènes et ingère des mesures via **MQTT**, **HTTP/REST** et **CoAP**, les normalise dans un modèle commun, les stocke, les affiche dans un dashboard, et déclenche des alertes configurables.

## Fonctionnalités (MVP)
- CRUD appareils (MQTT / HTTP / CoAP) avec configuration spécifique par protocole
- Ingestion HTTP : `POST /api/v1/ingest/http/{device_id}`
- Ingestion MQTT : abonnement broker Mosquitto (topic configurable)
- Ingestion CoAP : endpoint CoAP `coap://<host>:5683/iot/devices/{device_id}/telemetry`
- Normalisation vers un modèle de mesure commun (même pipeline pour les 3 protocoles)
- Stockage SQLite (SQLAlchemy)
- Dashboard + monitoring + alertes (frontend HTML/JS/Bootstrap/Chart.js)
- Simulateurs Python : HTTP, MQTT, CoAP
- Vérifications manuelles indispensables (pas de tests automatisés)

## Stack
- Python 3.11+ (testé avec Python 3.12)
- FastAPI + Uvicorn
- SQLAlchemy + SQLite
- Paho-MQTT (client MQTT)
- aiocoap (serveur/client CoAP)
- Frontend : HTML/CSS/JS + Bootstrap 5 + Chart.js (CDN)

## Structure
Voir l'arborescence du dépôt (`backend/`, `frontend/`, `simulators/`, `docs/`, `scripts/`).

## Prérequis
- Python 3.11+ installé
- (Pour MQTT) Mosquitto installé localement
- (Pour CoAP) `aiocoap` installé via `pip` (inclus dans `requirements.txt`)

## Installation (Windows PowerShell)
```powershell
cd "C:\Users\scame\OneDrive\Desktop\S9\Projet PFA"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Installation (Linux/macOS)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Lancement du backend
```powershell
.venv\Scripts\Activate.ps1
uvicorn backend.app.main:app --reload
```
- API: http://127.0.0.1:8000
- Santé: http://127.0.0.1:8000/health
- Swagger: http://127.0.0.1:8000/docs
- Frontend servi par le backend: http://127.0.0.1:8000/ (ou /ui/index.html)

Au démarrage, la base SQLite est créée automatiquement (`data/iot_platform.db`) et des appareils de démo sont seedés (MQTT/HTTP/CoAP) si la base est vide.

## Démarrer Mosquitto (MQTT)
Lancer Mosquitto sur `127.0.0.1:1883` (installation locale). Exemple (si installé) :
```powershell
mosquitto
```
Le backend s'abonne automatiquement au wildcard `iot/devices/+/telemetry` et aux topics des appareils MQTT actifs.

## Simulateurs

### HTTP
```powershell
.venv\Scripts\Activate.ps1
python simulators/http_device.py --url http://127.0.0.1:8000/api/v1/ingest/http/2 --interval 5
```

### MQTT (broker Mosquitto requis)
```powershell
.venv\Scripts\Activate.ps1
python simulators/mqtt_device.py --host 127.0.0.1 --port 1883 --topic iot/devices/1/telemetry --interval 5
```

### CoAP
```powershell
.venv\Scripts\Activate.ps1
python simulators/coap_device.py --host 127.0.0.1 --port 5683 --device-id 3 --interval 5
```

## Exemples de payloads

### HTTP (POST JSON)
```json
{"temperature": 24.8, "humidity": 61, "timestamp": "2026-12-09T14:30:00Z"}
```

### MQTT (topic `iot/devices/1/telemetry`)
```json
{"temperature": 26.5, "timestamp": "2026-12-09T14:30:00Z"}
```

### CoAP (POST coap://127.0.0.1:5683/iot/devices/3/telemetry)
```json
{"co2": 620, "temperature": 22.4, "timestamp": "2026-12-09T14:30:00Z"}
```

## Routes / ressources principales
- `GET /health` : santé backend + état MQTT/CoAP
- `GET/POST /api/v1/devices` : liste/création appareils
- `GET/PUT/DELETE /api/v1/devices/{id}` : détail/modification/suppression
- `POST /api/v1/ingest/http/{device_id}` : ingestion HTTP
- `GET /api/v1/measurements` : mesures (filtres `device_id`, `metric`, `start`, `end`, `limit`, `offset`)
- `GET /api/v1/measurements/latest` : dernières mesures
- `GET/POST /api/v1/alert-rules`, `PUT/DELETE /api/v1/alert-rules/{id}` : règles d'alerte
- `GET /api/v1/alerts`, `PATCH /api/v1/alerts/{id}/resolve` : alertes
- `GET /api/v1/dashboard/summary` : résumé dashboard
- CoAP : `coap://<host>:5683/iot/devices/{device_id}/telemetry` (POST/PUT JSON)

## Vérifications manuelles indispensables (pas de tests automatisés)
Voir `docs/manual-checks.md`. Minimum à vérifier :
1. Backend démarre et `/health` répond
2. Frontend s'ouvre
3. Smoke HTTP (mesure ingérée et visible)
4. Smoke MQTT (mesure ingérée et visible)
5. Smoke CoAP (mesure ingérée et visible)
6. Smoke alerte (déclenchement + résolution)

## Dépannage
- **MQTT déconnecté** : vérifier que Mosquitto tourne sur le port 1883 et que `MQTT_HOST/MQTT_PORT` sont corrects.
- **CoAP arrêté** : vérifier que `aiocoap` est installé et que le port 5683 est libre.
- **Port 8000 occupé** : lancer avec `--port 8001`.
- **Erreur CORS en ouvrant le HTML en fichier** : préférer l'URL `http://127.0.0.1:8000/` (frontend servi par le backend).
- **DB verrouillée (SQLite)** : éviter plusieurs processus écrivant massivement en parallèle (prototype local).

## Limites
- Authentification/autorisation non implémentée (prototype local)
- CoAP sans DTLS (sécurité transport à ajouter en production)
- Pas de tests automatisés (vérifications manuelles uniquement)
- Charge/performance non évaluées

## Contexte
Projet académique PFA : plateforme IoT générique, multiprotocole (MQTT/HTTP/CoAP), configurable.
