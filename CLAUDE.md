# CLAUDE.md — Contexte projet pour Claude (review / debug / extension)

> Ce fichier décrit **en détail** le projet tel qu'il est implémenté dans ce dépôt, pour permettre à Claude de comprendre l'architecture, de reviewer le code, de corriger des bugs et d'ajouter des fonctionnalités sans casser les invariants.
> Dernière mise à jour : 2026-12-12.

---

## 1) Vision et problème résolu

### Problème
Des appareils IoT hétérogènes envoient des mesures via des protocoles différents (MQTT, HTTP/REST, CoAP) et avec des formats de payload différents. Sans couche d'unification, chaque intégration devient spécifique, fragile et difficile à faire évoluer.

### Solution (ce que fait ce projet)
Une **plateforme IoT locale (prototype PFA)** qui :
- centralise la gestion des appareils (CRUD + configuration) ;
- ingère des mesures via **3 protocoles** : **MQTT**, **HTTP/REST**, **CoAP** ;
- **normalise** toutes les mesures vers un **modèle canonique commun** ;
- **stocke** les mesures dans une base SQLite ;
- **affiche** dashboard / monitoring / alertes dans une UI web ;
- **évalue des règles d'alerte** de seuil (configurables) de façon commune, quel que soit le protocole source ;
- fournit des **simulateurs** Python pour démontrer le système sans matériel réel.

### Les 3 exigences métier (invariants à préserver)
1. **Générique** : ajouter un type d'appareil/métrique ne doit pas nécessiter de nouvelle logique métier codée en dur par capteur. Les métriques sont des chaînes libres (`metric`) et les valeurs numériques.
2. **Multiprotocole** : MQTT, HTTP/REST et CoAP sont des chemins d'ingestion **réels** (pas un simple champ dans un formulaire). Les 3 alimentent le même pipeline.
3. **Configurable** : protocole/paramètres appareil et règles d'alerte se configurent via l'UI/API et sont persistés en DB (pas en dur dans le code).

---

## 2) État actuel (important pour review)

- **MVP implémenté** (backend + frontend + simulateurs + docs).
- **Pas de tests automatisés** (contrainte explicite). Vérifications manuelles uniquement (`docs/manual-checks.md`).
- **Vérifié manuellement (réel, dans cet environnement)** :
  - `py_compile` des modules backend/simulateurs : OK.
  - `GET /health` via app démarrée (lifespan/TestClient) : OK (`status=ok`, CoAP démarré).
  - Ingestion **HTTP** bout en bout : OK (2 mesures stockées, visibles API/dashboard).
  - Ingestion **CoAP** bout en bout (client aiocoap réel -> serveur CoAP) : OK (`2.01 Created`, 2 mesures stockées).
  - Ingestion **MQTT** contre Mosquitto 2 (conteneur Docker `pfa-mosquitto`, config `mosquitto-docker/`) : OK, 1 message = 1 mesure (bug de doublon corrigé), abonnements mis à jour à chaud.
  - UI dans un navigateur (5 pages, création/édition règles, alerte, résolution, actualisation auto 5 s) : OK.
- Diagrammes UML (7, Mermaid) : `uml_diagrams/` (sources `.mmd`, `index.html`, images SVG/PNG dans `images/`).
- La DB de démo locale peut exister dans `data/iot_platform.db` (ignorée par git).

---

## 3) Stack & dépendances

- Python 3.11+ (développé/testé avec 3.12)
- FastAPI 0.115.6 + Uvicorn 0.34.0
- SQLAlchemy 2.0.36 (mode sync) + SQLite
- Pydantic 2.10 / pydantic-settings 2.7
- paho-mqtt 2.1.0 (client MQTT)
- aiocoap 0.4.14 (serveur + client CoAP)
- Frontend : HTML/CSS/JS vanilla + Bootstrap 5.3 (CDN) + Chart.js 4.4 (CDN)
- Ruff (optionnel, pas imposé)

Fichier : `requirements.txt`. Config env : `.env` (non commité) basé sur `.env.example`.

---

## 4) Comment lancer / vérifier (Windows PowerShell)

```powershell
cd "C:\Users\scame\OneDrive\Desktop\S9\Projet PFA"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

- UI : http://127.0.0.1:8000/ (ou /ui/index.html)
- Health : http://127.0.0.1:8000/health
- Swagger : http://127.0.0.1:8000/docs

Simulateurs (autre terminal, venv activé) :
```powershell
python simulators/http_device.py --url http://127.0.0.1:8000/api/v1/ingest/http/2
python simulators/mqtt_device.py --host 127.0.0.1 --port 1883 --topic iot/devices/1/telemetry
python simulators/coap_device.py --host 127.0.0.1 --port 5683 --device-id 3
```

> MQTT nécessite un broker Mosquitto local (`127.0.0.1:1883`). CoAP est servi par le backend lui-même (UDP 5683).

---

## 5) Arborescence (rôle des dossiers)

```text
backend/app/
  main.py                 # point d'entrée FastAPI, lifespan, montage routes + frontend
  core/config.py          # Settings (pydantic-settings), lecture .env
  core/logging_config.py  # logging stdout
  db/database.py          # engine SQLAlchemy sync, SessionLocal, Base, get_db
  db/models.py            # modèles ORM: Device, Measurement, AlertRule, Alert
  schemas/                # schémas Pydantic (entrée/sortie API)
  adapters/               # parseurs protocole -> payload dict normalisable
    base.py               # Protocol (typing) d'adaptateur
    http_adapter.py
    mqtt_adapter.py
    coap_adapter.py
  services/               # logique métier
    device_service.py     # CRUD + lookups (topic MQTT, ressource CoAP)
    measurement_service.py# normalisation + validation + persistance + déclenchement alertes
    alert_service.py      # évaluation règles, anti-doublon, résolution
    mqtt_manager.py       # client MQTT paho (thread), subscribe + on_message
    coap_server.py        # serveur CoAP aiocoap (async), routage ressource dynamique
  api/routes/             # routes FastAPI
    devices.py
    ingestion.py          # POST /ingest/http/{device_id}
    measurements.py
    alerts.py             # alert-rules + alerts
    dashboard.py
frontend/                 # UI statique (servie par FastAPI)
  index.html              # dashboard
  devices.html            # liste appareils
  device-form.html        # création/modif (champs dynamiques par protocole)
  monitoring.html         # mesures + graphe + filtres
  alerts.html             # règles + alertes
  js/api.js               # helper fetch + rendu badges/format dates
  css/styles.css
simulators/
  http_device.py          # POST HTTP périodique
  mqtt_device.py          # publish MQTT périodique
  coap_device.py          # POST CoAP périodique (aiocoap)
scripts/seed.py           # seed idempotent (3 devices démo)
docs/                     # requirements/decisions/architecture/demo/defense/manual-checks
data/                     # (runtime, ignoré) SQLite DB
```

---

## 6) Architecture en couches (flux de données)

```text
Simulateur/Appareil
   |  MQTT (topic)  |  HTTP POST /api/v1/ingest/http/{id}  |  CoAP POST /iot/devices/{id}/telemetry
   v                v                                        v
MQTTManager      FastAPI route ingestion.py              CoAPManager/CoAPTelemetryResource
(paho callback)        |                                        |
   |              HTTPAdapter                           CoAPAdapter
MQTTAdapter            |                                        |
   +-------------------+-------------------+--------------------+
                                           v
                              measurement_service.ingest_measurements()
                                           |
                              normalize_payload()  (canonique)
                                           |
                              INSERT Measurement (SQLite)
                                           |
                              alert_service.evaluate_measurement()
                                           |
                              AlertRule / Alert (SQLite)
                                           v
                              API lecture (measurements/dashboard/alerts)
                                           v
                              Frontend (fetch /api/v1/...)
```

**Règle d'or** : les adaptateurs ne stockent rien et ne connaissent pas les alertes. Le service métier ne connaît pas les détails MQTT/HTTP/CoAP (il reçoit un `payload` dict + `protocol` + `Device`).

---

## 7) Modèle de données (SQLite / SQLAlchemy)

Fichier : `backend/app/db/models.py`. DB : `sqlite:///./data/iot_platform.db` (créée auto).

### `devices`
| Champ | Type | Notes |
|---|---|---|
| id | int PK | auto |
| name | str(120) | requis |
| device_type | str(80) | libre (ex: `temperature_sensor`) |
| protocol | str(10) | `MQTT` \| `HTTP` \| `COAP` (stocké en majuscules) |
| description | text nullable | |
| is_active | bool | défaut `true` |
| mqtt_topic | str(255) nullable | **requis si MQTT** (validé) |
| http_endpoint_hint | str(255) nullable | info affichage; défaut auto `/api/v1/ingest/http/{id}` |
| coap_resource | str(255) nullable | ressource CoAP; défaut auto `/iot/devices/{id}/telemetry` |
| metadata_json | JSON nullable | libre (location, metrics, etc.) |
| created_at / updated_at | datetime tz UTC | |

Relations : `measurements`, `alert_rules`, `alerts` (cascade delete-orphan).

### `measurements`
| Champ | Type | Notes |
|---|---|---|
| id | int PK | |
| device_id | FK devices.id | index, cascade delete |
| metric | str(80) | index (ex: `temperature`) |
| value | float | numérique fini (validé) |
| unit | str(30) nullable | |
| protocol | str(10) | protocole source (`MQTT`/`HTTP`/`COAP`) |
| measured_at | datetime tz UTC | index (horodatage mesure) |
| received_at | datetime tz UTC | horodatage réception |

### `alert_rules`
| Champ | Type | Notes |
|---|---|---|
| id | int PK | |
| device_id | FK devices.id | index |
| metric | str(80) | métrique surveillée |
| operator | str(10) | `gt` \| `gte` \| `lt` \| `lte` |
| threshold | float | |
| severity | str(20) | `info` \| `warning` \| `critical` |
| is_active | bool | |
| created_at | datetime tz UTC | |

### `alerts`
| Champ | Type | Notes |
|---|---|---|
| id | int PK | |
| device_id | FK devices.id | index |
| measurement_id | FK measurements.id nullable | SET NULL |
| rule_id | FK alert_rules.id nullable | SET NULL |
| metric / value / threshold / severity | | snapshot au moment du déclenchement |
| message | str(255) | lisible |
| status | str(20) | `active` \| `resolved` |
| created_at / resolved_at | datetime tz UTC | |

---

## 8) Contrat canonique & normalisation (cœur du système)

Fichier : `backend/app/services/measurement_service.py`.

### Canonical measurement (interne)
```json
{
  "device_id": 1,
  "protocol": "MQTT|HTTP|COAP",
  "metric": "temperature",
  "value": 25.4,
  "unit": "C",
  "measured_at": "<datetime UTC>"
}
```

### Formats de payload acceptés (ingestion)
Le normalisateur accepte 3 formes (pratique pour la généricité) :

1. **Flat (clé -> nombre)** (recommandé pour simulateurs) :
   ```json
   {"temperature": 25.4, "humidity": 60, "timestamp": "2026-12-09T14:30:00Z"}
   ```
   Chaque clé numérique (hors clés réservées) devient une mesure. `unit` absent.

2. **Liste explicite** :
   ```json
   {"measurements":[{"metric":"temperature","value":25.4,"unit":"C"}], "timestamp":"..."}
   ```

3. **Mesure unique** :
   ```json
   {"metric":"temperature","value":25.4,"unit":"C","timestamp":"..."}
   ```

Supporte aussi la forme `{"temperature": {"value": 25.4, "unit": "C"}}` pour les champs plats.

Clés réservées ignorées comme métriques : `timestamp, measured_at, measurements, metric, value, unit, device_id, protocol`.

### Validation
- `value` doit être un nombre fini (rejette bool, NaN/inf, non-numérique) -> `ValueError`.
- `timestamp` ISO 8601 (supporte suffixe `Z`), sinon maintenant UTC.
- payload vide / sans mesure valide -> `ValueError`.
- device inactif ou protocole mismatch -> `PermissionError`.
- device inconnu -> géré par la couche appelante (404 / ignore selon protocole).

### Transaction
`ingest_measurements()` : flush par mesure, appelle `evaluate_measurement()` (qui ne commit pas), puis **commit unique** en fin de fonction, puis refresh. (Note : un commentaire obsolète dans le code mentionne un ancien double-commit ; le comportement réel est un commit unique côté ingestion.)

---

## 9) Logique d'alertes

Fichier : `backend/app/services/alert_service.py`.

- Déclenchée après chaque mesure insérée (`evaluate_measurement`).
- Charge les règles actives du device pour la métrique.
- Opérateurs : `gt` (>), `gte` (>=), `lt` (<), `lte` (<=).
- **Anti-doublon** : si condition vraie ET une alerte active existe déjà pour cette règle -> ne rien créer.
- **Résolution** : si condition fausse ET une alerte active existe pour cette règle -> passe `status=resolved`, `resolved_at=now`.
- Pas de commit interne (le caller commit).

---

## 10) Détails par protocole (implémentation réelle)

### 10.1 HTTP
- **Entrée** : `POST /api/v1/ingest/http/{device_id}` (FastAPI, `backend/app/api/routes/ingestion.py`).
- Body JSON parsé par `HTTPAdapter.parse_message()` (pass-through, vérifie dict).
- Vérifie device existe (404) / protocole+actif (400) / payload valide (422).
- Réponse succès :
  ```json
  {"status":"success","device_id":2,"protocol":"HTTP","accepted_measurements":2,"measurement_ids":[1,2]}
  ```

### 10.2 MQTT
- **Manager** : `backend/app/services/mqtt_manager.py` (singleton `mqtt_manager`).
- Client paho-mqtt v2 (`CallbackAPIVersion.VERSION2`), `connect_async` + `loop_start()` (thread réseau paho).
- Au connect : subscribe wildcard `"{MQTT_TOPIC_PREFIX}/+/telemetry"` (défaut `iot/devices/+/telemetry`) + topics personnalisés des devices MQTT actifs **non couverts par le wildcard** (sinon double abonnement = mesures en double).
- `refresh_subscriptions()` est appelé au connect ET après chaque create/update/delete device (`api/routes/devices.py`, `_sync_mqtt`) : subscribe aux nouveaux topics, unsubscribe des topics abandonnés (set `_custom_topics` protégé par `_lock`).
- `on_message` : parse JSON via `MQTTAdapter` ; résout le device **uniquement** par `mqtt_topic` exact (parmi les devices protocole MQTT ; plus de fallback par id) ; vérifie protocole MQTT + actif ; appelle `ingest_measurements`.
- `{id}` dans `mqtt_topic` à la création est remplacé par l'id réel (comme pour HTTP/CoAP).
- **Résilience** : exceptions loggées, DB rollback, pas de crash du backend ; déconnexion MQTT loggée (`connected=False`).
- **Limite connue** : si le broker est déconnecté lors d'un CRUD, la mise à jour des abonnements est faite au prochain connect (pas immédiatement) ; un `mqtt_topic` resté sur un device non-MQTT n'est pas vidé (sans effet : la recherche filtre par protocole).

### 10.3 CoAP
- **Manager** : `backend/app/services/coap_server.py` (singleton `coap_manager`).
- Serveur aiocoap async (`Context.create_server_context`), démarré dans le lifespan FastAPI.
- Bind par défaut `127.0.0.1:5683` (fallback tenté). A aussi un transport WS aiocoap (port séparé, logué) — effet aiocoap, non utilisé par le projet.
- **Routage** : sous-classe `DynamicCoAPSite` override `_find_child_and_pathstripped_message` pour matcher :
  - `/iot/devices/{id}/telemetry` (pattern standard 4 segments) ;
  - toute ressource CoAP configurée en DB (`coap_resource` exact) ;
  - fallback `/iot/*` -> handler (répond 4.04 propre si device inconnu).
  Le handler reçoit le request avec le path original conservé.
- **Handler** (`CoAPTelemetryResource.render_post`/`render_put`) : extrait path, résout device, parse payload via `CoAPAdapter`, appelle `ingest_measurements` dans `asyncio.to_thread` (DB sync). Retourne codes CoAP : `2.01 Created` succès, `4.04` inconnu, `4.00` payload/protocole invalide, `4.03` inactif/mismatch, `5.00` erreur interne. Corps JSON.
- **Résolution device** : d'abord `coap_resource` exact en DB, sinon parse id depuis `/iot/devices/{id}/telemetry`.
- **Limite connue** : pas de DTLS ; pas d'observe ; un seul endpoint de télémétrie.

---

## 11) API (contrat)

Préfixe : `/api/v1` (configurable). Toutes les réponses JSON.

### Santé
- `GET /health` -> `{status, app, mqtt:{enabled,connected}, coap:{enabled,running}}`

### Devices
- `GET /api/v1/devices?protocol=&is_active=` -> liste
- `POST /api/v1/devices` -> 201 device
- `GET /api/v1/devices/{id}` -> device ou 404
- `PUT /api/v1/devices/{id}` -> device (validation protocole/cohérence)
- `DELETE /api/v1/devices/{id}` -> 204 (cascade mesures/alertes/règles)

Exemple création CoAP :
```json
{"name":"Capteur CO2","device_type":"co2_sensor","protocol":"COAP","coap_resource":"/iot/devices/3/telemetry","is_active":true}
```

### Ingestion HTTP
- `POST /api/v1/ingest/http/{device_id}` body JSON -> 200 succès / 404 inconnu / 400 inactif-mauvais protocole / 422 payload invalide

### Mesures
- `GET /api/v1/measurements?device_id=&metric=&start=&end=&limit=&offset=` (limit<=1000)
- `GET /api/v1/measurements/latest?limit=`
- `GET /api/v1/devices/{device_id}/measurements` : **non implémenté en route dédiée** (utiliser `/api/v1/measurements?device_id=...`) — écart mineur vs guide.

### Alert rules / Alerts
- `POST /api/v1/alert-rules` body `{device_id, metric, operator, threshold, severity, is_active}`
- `GET /api/v1/alert-rules?device_id=`
- `PUT /api/v1/alert-rules/{rule_id}`
- `DELETE /api/v1/alert-rules/{rule_id}`
- `GET /api/v1/alerts?status=&device_id=`
- `PATCH /api/v1/alerts/{alert_id}/resolve`

### Dashboard
- `GET /api/v1/dashboard/summary` -> `{total_devices, active_devices, inactive_devices, total_measurements, active_alerts, measurements_by_protocol, latest_measurements[]}`

---

## 12) Frontend

- Fichiers statiques servis par FastAPI sous `/ui` (et `/` renvoie `index.html`). Avantage : même origine -> pas de CORS.
- `frontend/js/api.js` : `API_BASE = ${origin}/api/v1`, helper `apiFetch`, échappement HTML (`esc`), badges protocole, `loadHealthBadge()`.
- Pages :
  - `index.html` : cartes stats + doughnut Chart.js par protocole + dernières mesures.
  - `devices.html` : table CRUD (modifier/activer/supprimer).
  - `device-form.html` : formulaire dynamique (affiche topic MQTT / endpoint HTTP / ressource CoAP selon protocole), création/édition.
  - `monitoring.html` : filtres device/métrique/limite + line chart + table.
  - `alerts.html` : création règle + liste règles + liste alertes (filtre statut) + résolution.
- Le frontend utilise les endpoints réels ci-dessus. Il suppose que l'API est sur la même origine.

---

## 13) Simulateurs

- `simulators/http_device.py` : POST JSON périodique (urllib, stdlib) vers l'URL d'ingestion. Args `--url --interval --device-id`.
- `simulators/mqtt_device.py` : publish paho-mqtt périodique. Args `--host --port --topic --interval`.
- `simulators/coap_device.py` : POST aiocoap périodique (async). Args `--host --port --device-id --resource --interval`.

Les 3 génèrent des payloads **flat** (format 1) avec `timestamp` ISO UTC.

---

## 14) Configuration (env)

Voir `.env.example`. Variables clés :
- `DATABASE_URL` (défaut `sqlite:///./data/iot_platform.db`)
- `API_PREFIX` (`/api/v1`)
- `CORS_ORIGINS`
- `MQTT_ENABLED/HOST/PORT/TOPIC_PREFIX/CLIENT_ID`
- `COAP_ENABLED/HOST/PORT` (défaut host `127.0.0.1`)

---

## 15) Décisions d'implémentation & limites connues (à connaître pour review)

1. **Sync SQLAlchemy** (pas async) : simple/fiable avec SQLite. CoAP/MQTT appellent le code DB via thread (`asyncio.to_thread` côté CoAP ; callback thread paho côté MQTT).
2. **Seed auto au démarrage** si table devices vide (3 devices : MQTT id/topic prévisibles, HTTP, COAP). Les IDs dépendent de l'état de la DB.
3. **Dates** : colonne `DateTime` personnalisée (`db/models.py`, TypeDecorator) : stockage UTC naïf (compatible bases existantes), lecture UTC avec fuseau → l'API renvoie des dates avec `Z`/`+00:00` ; filtres `start/end` acceptent tout fuseau.
4. **Pas d'endpoint `/api/v1/devices/{id}/measurements`** dédié (le filtrage via `/measurements?device_id=` existe). Écart mineur avec le guide.
5. **CoAP bind** : défaut 127.0.0.1 pour éviter erreur any-address sur Windows/aiocoap. En déploiement LAN, mettre `COAP_HOST=0.0.0.0` (ou IP) et tester.
6. **Pas d'auth** (ni HTTP, ni MQTT, ni CoAP/DTLS). Prototype local.
7. **Pas de migrations Alembic** : `Base.metadata.create_all()` au démarrage.
8. **Pas de tests automatisés** par contrainte projet. Les vérifications sont dans `docs/manual-checks.md`.
9. **Frontend CDN** (Bootstrap/Chart.js) : nécessite internet pour le rendu optimal (acceptable en dev ; à noter pour démo offline).
10. **`metadata_json.metrics`** est informatif (seed) mais pas imposé par le moteur d'ingestion (le moteur accepte toute métrique numérique) — cohérent avec la généricité, mais à documenter si on veut restreindre.
11. **Commentaire obsolète** dans `measurement_service.ingest_measurements` ("evaluate_measurement commits internally...") : le code réel ne commite qu'une fois à la fin ; `evaluate_measurement` ne commit pas. À nettoyer.
12. **CORS** permissif par défaut (`*` méthodes/headers, origines depuis env).

---

## 16) Guide d'extension (comment modifier sans casser)

### Ajouter un nouveau type de capteur / métrique
- Aucune modification code requise : créer un device (UI/API) avec le bon protocole et envoyer des mesures dont les clés sont les métriques (ou format liste). Le stockage/alerte/monitoring sont génériques.

### Ajouter un nouvel opérateur d'alerte
- `backend/app/services/alert_service.py` : ajouter le cas dans `_matches()`.
- `backend/app/schemas/alert.py` : étendre `Operator`.
- `frontend/alerts.html` : ajouter l'option dans le `<select>`.

### Ajouter un nouveau protocole (pattern à suivre)
1. Créer `backend/app/adapters/<proto>_adapter.py` avec `parse_message(raw_message, device_config) -> dict`.
2. Créer le point d'entrée (listener/route) qui : résout le device, vérifie protocole+actif, parse via adaptateur, appelle `measurement_service.ingest_measurements(db, device, payload, protocol="XXX")`.
3. Ajouter le champ de config protocole dans `Device` (model + schema + service + UI form).
4. Ajouter le simulateur `simulators/<proto>_device.py`.
5. Mettre à jour UI (badge, filtres), docs, `/health` si pertinent.
6. **Ne pas** modifier le service de normalisation/stockage/alertes sauf besoin transverse réel.

### Ajouter une route API
- Créer/étendre un routeur dans `backend/app/api/routes/`, l'inclure dans `main.py` avec `api_prefix`.

### Modifier le modèle DB
- Mettre à jour `db/models.py` + schémas + services + routes + UI.
- Pas d'Alembic : en dev, supprimer `data/iot_platform.db` pour recréer (ou migrer manuellement).

---

## 17) Carte des fichiers "sensibles"

- `backend/app/services/measurement_service.py` : cœur normalisation/validation/ingestion (toucher avec précaution).
- `backend/app/services/alert_service.py` : sémantique des alertes (anti-doublon/résolution).
- `backend/app/services/coap_server.py` : routage aiocoap spécifique à la version 0.4.x (ne pas remettre `get_resource_for`).
- `backend/app/services/mqtt_manager.py` : callbacks paho v2 + threading + DB session par message.
- `backend/app/main.py` : wiring lifespan (ordre start/stop).
- `frontend/js/api.js` : contrat client API.

---

## 18) Commandes de contrôle rapide (manuel)

```powershell
# Syntaxe
python -m py_compile backend/app/main.py

# Démarrage + health
uvicorn backend.app.main:app --reload
# puis: curl http://127.0.0.1:8000/health

# Smoke HTTP
curl -X POST http://127.0.0.1:8000/api/v1/ingest/http/2 -H "Content-Type: application/json" -d "{\"temperature\":25,\"humidity\":50}"

# Smoke CoAP
python simulators/coap_device.py --device-id 3 --interval 2

# Smoke MQTT (broker requis)
python simulators/mqtt_device.py --topic iot/devices/1/telemetry --interval 2
```

---

## 19) Résumé exécutif (pour Claude)

- Monolithe FastAPI + SQLite, UI statique servie par le backend.
- 3 adaptateurs (HTTP/MQTT/CoAP) -> 1 normalisateur -> 1 service d'ingestion -> 1 table mesures -> 1 moteur d'alertes.
- Le projet est **fonctionnel en MVP** (HTTP+CoAP vérifiés bout en bout ; MQTT implémenté, à valider avec broker réel).
- Priorité en review : robustesse (gestion erreurs/temps réel MQTT refresh), cohérence doc/code mineure, sécurité locale basique, et UX de démo. Ne pas ajouter de tests automatisés.
