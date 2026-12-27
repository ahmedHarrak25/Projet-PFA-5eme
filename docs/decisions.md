# Décisions

## Conserver
- FastAPI + SQLAlchemy + SQLite (prototype local, simple).
- Pipeline commun de normalisation des mesures (factorisation inter-protocoles).
- MQTT via broker Mosquitto + client Paho intégré backend.
- UI simple HTML/JS servie par FastAPI.

## Tranche 1 (migration)
- Migrations SQLite additives/idempotentes, exécutées au démarrage après `create_all()`.
- Suivi version: table `schema_migrations` + `PRAGMA user_version`.
- Pas de suppression/recréation de `data/iot_platform.db`.
- Compat legacy alert rules: colonnes `device_id/metric/operator/threshold` conservées + ajout `conditions_json` (1 condition).

## Tranche 2 (formats/mapping)
- `message_format` + `mapping_spec` par device.
- Décodeurs: JSON, binary, CSV, key_value.
- JSON sans mapping reste en mode legacy (compat payloads actuels).
- Preview `POST /api/v1/message-preview` (validation + résultat normalisé, aucune écriture DB).

## Tranches 4-6 (réseau/protocoles)
- Bind/advertise séparés dans config.
- CoAP bind explicite (pas d'élargissement silencieux de portée).
- TCP/UDP: framing/enveloppe simple avec `device_id` uint32 big-endian préfixé (choix MVP robuste, pas d'inférence fragile).
- WebSocket: endpoint FastAPI, auth légère/origine configurable (prototype).

## Tranche 7 (alertes)
- Règles multi-conditions `all/any` + `max_age_seconds`.
- Évaluation sur ingestion (pas de scheduler périodique en MVP).
- Snapshot déclencheur + ack/resolve + historique.

## Différer
- Auth forte/RBAC/JWT.
- DTLS CoAP / TLS MQTT obligatoire.
- Moteur d'alertes distribué/temps réel périodique.
- Observabilité production (metrics/traces centralisées).
- Tests automatisés (interdits par consigne).
