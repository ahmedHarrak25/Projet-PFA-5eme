# Architecture

## Vue logique
- **Sources** : simulateurs/appareils MQTT, HTTP, CoAP, TCP, UDP, WebSocket.
- **Entrées** :
  - HTTP: `POST /api/v1/ingest/http/{device_id}` (FastAPI)
  - MQTT: broker Mosquitto -> client Paho backend
  - CoAP: serveur aiocoap UDP (`/iot/devices/{id}/telemetry`)
  - TCP: serveur asyncio (framing raw/newline/length_prefixed)
  - UDP: serveur datagramme asyncio
  - WebSocket: `WS /api/v1/ingest/ws/{device_id}`
- **Décodage/mapping** : `message_decoder` + `mapping_service` selon `device.message_format/mapping_spec` (json/binary/csv/key_value).
- **Service commun** : `measurement_service` (validation, normalisation canonique, persistance) + `alert_service` (évaluation règles).
- **Stockage** : SQLite (`devices`, `measurements`, `alert_rules`, `alerts`, `schema_migrations`).
- **API consultation/UI** : devices, measurements/series, alerts/alert-rules, dashboard; frontend Bootstrap/Chart.js.

## Flux commun
1. Réception (protocole)
2. Résolution device + contrôles (existe, actif, protocole)
3. Décodage brut + mapping (ou legacy JSON)
4. Normalisation canonique
5. Insert `measurements`
6. Évaluation règles d'alerte
7. Exposition API/UI

## Migrations SQLite
- Démarrage: `create_all()` puis migrations additives/idempotentes.
- `schema_migrations` + `PRAGMA user_version`.
- Tranche 1: colonnes device/alert évolutives sans perte de données.

## Réseau
- Bind et advertise séparés (`.env`).
- CoAP: pas de fallback loopback silencieux; fallback explicite seulement via `COAP_ALLOW_LOOPBACK_FALLBACK=true`.

## Extensibilité
Nouveau protocole = point d'entrée + résolution device + appel `ingest_raw_message()`. Nouveau format = décodeur/mapping, sans casser le pipeline commun.
