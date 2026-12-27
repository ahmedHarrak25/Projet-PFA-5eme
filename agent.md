# agent.md — Journal de pilotage (mémoire de l'agent IA)

> Fichier de rafraîchissement : ce qui a été fait, les erreurs rencontrées/résolues, et les prochaines étapes.
> Dernière mise à jour : 2026-12-09

## 1) Contexte du projet

- **Projet** : Plateforme IoT générique, multiprotocole et configurable (PFA).
- **Doc de référence** : `guide_agent_IA_PFA_plateforme_IoT.md`.
- **Réalisation** : entièrement par l'agent IA.
- **Protocoles MVP** : MQTT, HTTP/REST, **CoAP**.
- **Contrainte qualité** : **aucun test automatisé** ; uniquement vérifications manuelles indispensables.
- **Pas de planning calendaire imposé** : l'agent choisit l'ordre/rythme.

## 2) Ce qui a été fait

### 2.1 Mise à jour du cahier de pilotage
- `guide_agent_IA_PFA_plateforme_IoT.md` mis à jour (tests auto supprimés, planning 14 jours supprimé, binôme supprimé, CoAP ajouté partout : archi, modèle, API, config UI, simulateur, démo, critères, docs).

### 2.2 Implémentation du projet (MVP)
- **Structure** créée (`backend/`, `frontend/`, `simulators/`, `docs/`, `scripts/`, `rapport/`).
- **Backend FastAPI** (`backend/app/main.py`) : lifespan (init DB, seed, start MQTT/CoAP), CORS, montage frontend `/ui`.
- **DB SQLite + SQLAlchemy** : modèles `Device`, `Measurement`, `AlertRule`, `Alert` (`backend/app/db/`).
- **Schemas Pydantic** : devices/measurements/alerts.
- **Services** :
  - `device_service.py` : CRUD + lookup par topic MQTT / ressource CoAP.
  - `measurement_service.py` : normalisation payload (formats plat/liste/single) + validation + persistance + évaluation alertes.
  - `alert_service.py` : règles `gt/gte/lt/lte`, anti-doublon alerte active, résolution au retour à la normale.
  - `mqtt_manager.py` : client Paho (subscribe wildcard + topics devices), ingestion via adaptateur.
  - `coap_server.py` : serveur aiocoap (ressource dynamique `/iot/devices/{id}/telemetry` + ressource configurée), ingestion via adaptateur.
- **Adaptateurs** : `http_adapter.py`, `mqtt_adapter.py`, `coap_adapter.py` (parse -> payload normalisable, même pipeline métier).
- **API** (`/api/v1`) : devices CRUD, ingestion HTTP, measurements (filtres), alert-rules/alerts, dashboard summary, `/health`.
- **Frontend** (HTML/JS/Bootstrap/Chart.js) : `index.html` (dashboard), `devices.html`, `device-form.html` (champs dynamiques MQTT/HTTP/CoAP), `monitoring.html` (filtres + graphe), `alerts.html` (règles + alertes).
- **Simulateurs** : `simulators/http_device.py`, `simulators/mqtt_device.py`, `simulators/coap_device.py`.
- **Docs/outils** : `README.md`, `.env.example`, `.gitignore`, `requirements.txt`, `scripts/seed.py`, `docs/manual-checks.md`, `docs/requirements.md`, `docs/decisions.md`, `docs/architecture.md`, `docs/demo-script.md`, `docs/defense-qa.md`.

## 3) Vérifications manuelles effectuées (réelles)

- `python -m py_compile ...` sur backend/simulateurs : **OK** (syntaxe).
- Installation dépendances `pip install -r requirements.txt` : **OK** (aiocoap/paho/fastapi/sqlalchemy installés).
- Smoke import + lifespan + `/health` (TestClient) : **PASS** (`status=ok`, CoAP démarré sur 127.0.0.1:5683).
- Smoke HTTP bout en bout (TestClient, device seedé HTTP id=2) : **PASS** (`accepted_measurements=2`, mesures visibles API/dashboard, protocole HTTP).
- Smoke CoAP bout en bout (serveur CoAP réel + client aiocoap vers `coap://127.0.0.1:5683/iot/devices/3/telemetry`) : **PASS** (`2.01 Created`, 2 mesures COAP stockées en DB).
- MQTT bout en bout contre broker Mosquitto réel : **BLOCKED** dans cet environnement (broker non vérifié/lancé ici) ; code + simulateur prêts.
- UI navigateur + alerte bout en bout : **BLOCKED** (à valider manuellement en local).

Détails consignés dans `docs/manual-checks.md`.

## 4) Erreurs rencontrées et résolutions

1. **Accents corrompus en console PowerShell (mojibake)**  
   - Cause : encodage console != UTF-8.  
   - Fix : lecture/écriture Python `encoding='utf-8'`, `$env:PYTHONIOENCODING='utf-8'`.

2. **Scripts inline PowerShell fragiles (here-doc/quoting)**  
   - Cause : syntaxe bash/heredoc incompatible PowerShell.  
   - Fix : scripts `.py` temporaires via outil `write`, puis exécution `python script.py`.

3. **Patch du guide par remplacements exacts échoués (`NOT FOUND`)**  
   - Cause : ancres trop spécifiques / texte réel différent.  
   - Fix : remplacements par sections (regex sur titres) + remplacements tolérants + retouches ciblées.

4. **CoAP ne démarrait pas (`The transport can not be bound to any-address`)**  
   - Cause : bind `0.0.0.0` problématique sur l'environnement (aiocoap/UDP).  
   - Fix : défaut `COAP_HOST=127.0.0.1` + fallback de bind dans `coap_server.py`.

5. **CoAP renvoyait `4.04 Not Found` malgré un device existant**  
   - Cause : override `get_resource_for` (inexistant dans aiocoap 0.4.14 `Site`) ; le routage par défaut ne trouvait pas la ressource dynamique.  
   - Fix : override de `_find_child_and_pathstripped_message` pour router `/iot/devices/{id}/telemetry` (et ressources CoAP configurées) vers le handler telemetry, en conservant le path original.

6. **`pip install` affiché en erreur PowerShell (NativeCommandError) alors que succès**  
   - Cause : stderr pip capturé via `2>&1` traité comme erreur par PowerShell.  
   - Fix : vérification par la ligne `Successfully installed ...` et tests d'import.

## 5) Décisions / points d'attention

- SQLAlchemy **sync** + SQLite pour simplicité/robustesse locale.
- CoAP : bind par défaut `127.0.0.1:5683` (local). Le handler résout le device par ressource configurée ou par pattern `/iot/devices/{id}/telemetry`.
- MQTT : wildcard `iot/devices/+/telemetry` + topics DB ; pas de crash si broker absent.
- Normalisation commune : HTTP/MQTT/CoAP -> même service -> même table `measurements` -> mêmes alertes.
- Frontend servi par FastAPI (`/ui`) pour éviter CORS.
- Aucune dépendance de test ajoutée/exécutée.

## 6) Prochaines étapes

1. **Valider en local réel (manuel)** : lancer backend + ouvrir UI navigateur, vérifier dashboard/pages.
2. **Smoke MQTT réel** : installer/lancer Mosquitto, publier via `simulators/mqtt_device.py`, confirmer mesure en UI/API.
3. **Smoke alerte UI** : créer règle seuil, déclencher puis résoudre.
4. **Ajustements UX mineurs** si besoin (messages d'erreur, affichage état MQTT/CoAP).
5. **Compléter docs de livraison** : captures/rapport PDF si requis par l'encadrant, remplir `docs/manual-checks.md` avec preuves locales.
6. **Nettoyage final** : vérifier `.env` non versionné, DB locale ignorée, README relu.


## 8) Evolution tranches (PLAN.md) - 2026-12-27

### Fait
- Tranche 1: migration SQLite additive/idempotente (ackend/app/db/migrations.py, scripts/migrate_db.py), schema_migrations + PRAGMA user_version, startup hook dans main.py. Colonnes/config alertes multi-device pr?par?es. DB r?elle existante conserv?e (d?j? v2).
- Tranche 2: message_decoder.py + mapping_service.py (json/binary/csv/key_value, JSON pointer). POST /api/v1/message-preview. Ingestion HTTP lit corps brut; MQTT/CoAP passent payload brut; pipeline commun measurement_service.ingest_raw_message(). Legacy JSON sans mapping conserv?.
- Tranche 3: UI device-form (format + mapping JSON + sample + bouton preview) et colonne format dans devices.
- Tranche 4: config bind/advertise (.env.example, config.py), /health d?taill?, CoAP sans ?largissement silencieux (fallback loopback explicite seulement).
- Tranche 5: serveurs TCP/UDP (	cp_server.py, udp_server.py, socket_framing.py) + int?gration lifecycle/health + simulateurs TCP/UDP. Enveloppe device_id uint32 big-endian.
- Tranche 6: WebSocket ingestion WS /api/v1/ingest/ws/{device_id} + simulateur WS + ack JSON.
- Tranche 7: alertes multi-conditions all/any, max_age_seconds, snapshot, ack, resolve reason, endpoints d?tail/ack.
- Tranche 8: UI lert-rules.html + lerts.html (actives/historique, inspect/ack/resolve).
- Tranche 9: endpoint POST /api/v1/measurements/series + GET /api/v1/devices/{id}/metrics; monitoring UI multi-s?ries (line/bar/area/scatter), axes Y par unit?, auto-refresh.
- Tranche 10: README/docs mis ? jour (architecture/decisions/requirements/manual-checks), simulateurs HTTP/MQTT/CoAP enrichis (host/port/mode fixed/random/format), ajout d?pendance websockets.

### V?rifications r?elles ex?cut?es
- python -m compileall -q backend simulators scripts -> PASS.
- Migration smoke (copie DB legacy synth?tique v1 + dry-run DB r?elle) -> PASS.
- Smoke Tranche 2 (TestClient): preview+ingest JSON mapping, binary/CSV/key_value, invalid reject, legacy JSON -> PASS.
- Smoke Tranche 5 (asyncio): TCP length_prefixed + UDP ingestion + stockage -> PASS.
- Smoke Tranche 6 (TestClient websocket): ack + stockage -> PASS.
- Smoke Tranche 7: r?gle multi-device all + snapshot + r?solution -> PASS.
- Smoke Tranche 9: /devices/{id}/metrics + /measurements/series -> PASS.

### Incidents / r?solutions
- migrations.py: dry-run transaction pouvait laisser un lock; ajout rollback explicite.
- coap_server.py vid? accidentellement pendant un patch; restaur? depuis HEAD puis patchs r?appliqu?s.
- Patch PowerShell quoting fragile: pr?f?rer scripts Python temporaires pour remplacements multi-lignes.
- Smoke Tranche 9 lanc? sans env isol? a pollu? la DB r?elle avec devices D1/D2; donn?es de test supprim?es imm?diatement (devices/measurements nettoy?s, DB revenue ? 3 devices).

### Reste ? valider manuellement (r?seau/UI r?els)
- MQTT r?el Mosquitto, CoAP sur port libre, TCP/UDP/WS en LAN r?el, UI navigateur compl?te.

## 7) Commandes utiles

```powershell
cd "C:\Users\scame\OneDrive\Desktop\S9\Projet PFA"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
# UI: http://127.0.0.1:8000/
# Simulateurs:
python simulators/http_device.py --url http://127.0.0.1:8000/api/v1/ingest/http/2
python simulators/mqtt_device.py --host 127.0.0.1 --port 1883 --topic iot/devices/1/telemetry
python simulators/coap_device.py --host 127.0.0.1 --port 5683 --device-id 3
```
